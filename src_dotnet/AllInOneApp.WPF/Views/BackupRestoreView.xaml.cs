using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace AllInOneApp.WPF.Views
{
    public partial class BackupRestoreView : System.Windows.Controls.UserControl
    {
        public ObservableCollection<StorageInfo> StorageSummary { get; set; } = new ObservableCollection<StorageInfo>();
        private dynamic _shell;
        private string _destPath = "";
        private Dictionary<string, List<dynamic>> _categoryFiles = new Dictionary<string, List<dynamic>>();
        private Dictionary<string, long> _categoryByteSizes = new Dictionary<string, long>();

        public BackupRestoreView()
        {
            InitializeComponent();
            StorageTable.ItemsSource = StorageSummary;
            try
            {
                Type shellType = Type.GetTypeFromProgID("Shell.Application");
                _shell = Activator.CreateInstance(shellType);
            }
            catch { }
        }

        private void BrowseClick(object sender, RoutedEventArgs e)
        {
            var dlg = new System.Windows.Forms.FolderBrowserDialog();
            if (dlg.ShowDialog() == System.Windows.Forms.DialogResult.OK)
            {
                _destPath = dlg.SelectedPath;
                ProgressText.Text = $"Destination: {_destPath}";
            }
        }

        private void CheckAll_Checked(object sender, RoutedEventArgs e) { foreach (var item in StorageSummary) item.IsSelected = true; UpdateGrandTotal(); }
        private void CheckAll_Unchecked(object sender, RoutedEventArgs e) { foreach (var item in StorageSummary) item.IsSelected = false; UpdateGrandTotal(); }
        private void CategoryCheckbox_Click(object sender, RoutedEventArgs e) => UpdateGrandTotal();

        public void UpdateGrandTotal()
        {
            long selectedBytes = 0;
            foreach (var item in StorageSummary)
            {
                if (item.IsSelected && _categoryByteSizes.ContainsKey(item.Category))
                    selectedBytes += _categoryByteSizes[item.Category];
            }
            GrandTotalSizeText.Text = FormatSize(selectedBytes);
        }

        private async void ScanDeviceClick(object sender, RoutedEventArgs e)
        {
            var mainWindow = Window.GetWindow(this) as MainWindow;
            string deviceName = mainWindow?.SelectedDevice ?? "";
            if (string.IsNullOrEmpty(deviceName))
            {
                System.Windows.MessageBox.Show("Connect device first.");
                return;
            }

            StorageSummary.Clear();
            _categoryFiles.Clear();
            _categoryByteSizes.Clear();
            ProgressText.Text = "Analyzing hardware storage...";
            BackupProgress.IsIndeterminate = true;

            await Task.Run(() =>
            {
                dynamic computer = _shell.NameSpace(17);
                dynamic device = null;
                foreach (dynamic item in computer.Items())
                {
                    if (item.Name.Contains(deviceName, StringComparison.OrdinalIgnoreCase) || deviceName.Contains(item.Name, StringComparison.OrdinalIgnoreCase))
                    {
                        device = item.GetFolder;
                        break;
                    }
                }

                if (device == null) return;
                if (device.Items().Count > 0) device = device.Items().Item(0).GetFolder;

                // Dynamically find the Size column index for this device
                int sizeColumnIndex = -1;
                for (int i = 0; i < 300; i++)
                {
                    string header = device.GetDetailsOf(null, i);
                    if (header.Equals("Size", StringComparison.OrdinalIgnoreCase)) { sizeColumnIndex = i; break; }
                }
                if (sizeColumnIndex == -1) sizeColumnIndex = 1; // Fallback to common index

                var categories = new Dictionary<string, string[]>
                {
                    { "Photos & Images", new[] { ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".heic" } },
                    { "Videos & Movies", new[] { ".mp4", ".avi", ".mkv", ".mov" } },
                    { "Music & Audio", new[] { ".mp3", ".wav", ".flac", ".m4a" } },
                    { "Documents", new[] { ".pdf", ".docx", ".txt", ".xlsx" } },
                    { "Compressed", new[] { ".zip", ".rar", ".7z" } },
                    { "APKs", new[] { ".apk" } }
                };

                foreach (var cat in categories)
                {
                    var files = new List<dynamic>();
                    long catBytes = 0;
                    ScanRecursivePrecision(device, cat.Value, files, ref catBytes, sizeColumnIndex);
                    
                    _categoryFiles[cat.Key] = files;
                    _categoryByteSizes[cat.Key] = catBytes;

                    Dispatcher.Invoke(() =>
                    {
                        StorageSummary.Add(new StorageInfo
                        {
                            Category = cat.Key,
                            Count = files.Count,
                            Size = FormatSize(catBytes),
                            IsSelected = true,
                            Status = files.Count > 0 ? "Ready" : "Empty",
                            StatusColor = files.Count > 0 ? System.Windows.Media.Brushes.Green : System.Windows.Media.Brushes.Gray
                        });
                        UpdateGrandTotal();
                    });
                }
            });

            BackupProgress.IsIndeterminate = false;
            ProgressText.Text = "Precision Scan Complete.";
        }

        private void ScanRecursivePrecision(dynamic folder, string[] exts, List<dynamic> result, ref long totalBytes, int sizeIdx)
        {
            try
            {
                foreach (dynamic item in folder.Items())
                {
                    if (item.IsFolder)
                    {
                        string n = item.Name.ToLower();
                        if (n.StartsWith(".") || n == "android") continue;
                        ScanRecursivePrecision(item.GetFolder, exts, result, ref totalBytes, sizeIdx);
                    }
                    else
                    {
                        string ext = Path.GetExtension(item.Name).ToLower();
                        if (exts.Contains(ext))
                        {
                            result.Add(item);
                            // MTP Precision Size Retrieval
                            long s = 0;
                            try { s = (long)item.Size; } catch { }
                            
                            if (s <= 0)
                            {
                                try {
                                    string detail = folder.GetDetailsOf(item, sizeIdx);
                                    s = ParsePrecisionSize(detail);
                                } catch { }
                            }
                            totalBytes += s;
                        }
                    }
                }
            } catch { }
        }

        private long ParsePrecisionSize(string detail)
        {
            if (string.IsNullOrWhiteSpace(detail)) return 0;
            try
            {
                // Remove non-numeric characters except decimal/comma
                string clean = new string(detail.Where(c => char.IsDigit(c) || c == '.' || c == ',').ToArray());
                if (string.IsNullOrEmpty(clean)) return 0;
                
                double val = double.Parse(clean.Replace(",", ""));
                string upper = detail.ToUpper();
                
                if (upper.Contains("KB")) return (long)(val * 1024);
                if (upper.Contains("MB")) return (long)(val * 1024 * 1024);
                if (upper.Contains("GB")) return (long)(val * 1024 * 1024 * 1024);
                if (upper.Contains("TB")) return (long)(val * 1024 * 1024 * 1024 * 1024);
                return (long)val;
            } catch { return 0; }
        }

        public string FormatSize(long size)
        {
            if (size <= 0) return "0.00 MB";
            string[] units = { "B", "KB", "MB", "GB", "TB" };
            double dblSize = size;
            int i = 0;
            while (dblSize >= 1024 && i < units.Length - 1) { dblSize /= 1024; i++; }
            return $"{dblSize:F2} {units[i]}";
        }

        private async void StartBackupClick(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_destPath)) { System.Windows.MessageBox.Show("Select destination."); return; }
            var selected = StorageSummary.Where(x => x.IsSelected && x.Count > 0).ToList();
            if (!selected.Any()) { System.Windows.MessageBox.Show("Select categories."); return; }

            var allFiles = new List<dynamic>();
            foreach (var cat in selected) allFiles.AddRange(_categoryFiles[cat.Category]);

            BackupProgress.Maximum = allFiles.Count;
            BackupProgress.Value = 0;

            await Task.Run(() =>
            {
                dynamic destFolder = _shell.NameSpace(_destPath);
                for (int i = 0; i < allFiles.Count; i++)
                {
                    var file = allFiles[i];
                    try { destFolder.CopyHere(file, 16); } catch { }
                    int cur = i + 1;
                    Dispatcher.Invoke(() => { BackupProgress.Value = cur; ProgressText.Text = $"Backing up: {file.Name} ({cur}/{allFiles.Count})"; });
                }
            });
            System.Windows.MessageBox.Show("Backup Complete!");
            ProgressText.Text = "Ready";
        }
    }

    public class StorageInfo : System.ComponentModel.INotifyPropertyChanged
    {
        private bool _isSelected;
        public bool IsSelected { get => _isSelected; set { _isSelected = value; OnPropertyChanged("IsSelected"); } }
        public string Category { get; set; } = "";
        public int Count { get; set; }
        public string Size { get; set; } = "";
        public string Status { get; set; } = "";
        public System.Windows.Media.Brush StatusColor { get; set; } = System.Windows.Media.Brushes.Black;
        public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
        protected void OnPropertyChanged(string name) => PropertyChanged?.Invoke(this, new System.ComponentModel.PropertyChangedEventArgs(name));
    }
}