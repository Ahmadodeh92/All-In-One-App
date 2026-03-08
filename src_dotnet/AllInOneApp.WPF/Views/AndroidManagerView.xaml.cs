using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media.Imaging;

namespace AllInOneApp.WPF.Views
{
    public partial class AndroidManagerView : System.Windows.Controls.UserControl
    {
        public ObservableCollection<FileItem> Items { get; set; } = new ObservableCollection<FileItem>();
        private dynamic _shell;
        private dynamic _currentFolder;
        private Stack<dynamic> _navigationHistory = new Stack<dynamic>();
        private string _tempPath = Path.Combine(Path.GetTempPath(), "AllInOnePreview");
        private int _sizeColumnIndex = -1;

        public AndroidManagerView()
        {
            InitializeComponent();
            FileListView.ItemsSource = Items;
            FileListView.SelectionChanged += FileListView_SelectionChanged;

            if (!Directory.Exists(_tempPath)) Directory.CreateDirectory(_tempPath);

            try
            {
                Type shellType = Type.GetTypeFromProgID("Shell.Application");
                _shell = Activator.CreateInstance(shellType);
                LoadRoot();
            }
            catch (Exception ex)
            {
                System.Windows.MessageBox.Show("Error initializing Shell API: " + ex.Message);
            }
        }

        private void LoadRoot()
        {
            var mainWindow = Window.GetWindow(this) as MainWindow;
            string deviceName = mainWindow?.SelectedDevice ?? "";

            if (string.IsNullOrEmpty(deviceName))
            {
                PathBox.Text = "Waiting for connection...";
                return;
            }

            try
            {
                dynamic computer = _shell.NameSpace(17); 
                dynamic foundDevice = null;

                // Robust filtering: Ignore items that clearly aren't phones (like ADB interfaces)
                foreach (dynamic item in computer.Items())
                {
                    string itemName = item.Name;
                    if (itemName.Contains("ADB", StringComparison.OrdinalIgnoreCase)) continue;

                    if (itemName.IndexOf(deviceName, StringComparison.OrdinalIgnoreCase) >= 0 || 
                        deviceName.IndexOf(itemName, StringComparison.OrdinalIgnoreCase) >= 0)
                    {
                        foundDevice = item;
                        break;
                    }
                }

                if (foundDevice != null)
                {
                    dynamic deviceFolder = foundDevice.GetFolder;
                    // Find the actual storage (Phone/Internal Storage)
                    if (deviceFolder.Items().Count > 0)
                    {
                        // Look for common storage names or just pick the first one with items
                        var storageItem = deviceFolder.Items().Item(0);
                        foreach(dynamic sub in deviceFolder.Items())
                        {
                            if (sub.Name.Contains("Storage") || sub.Name.Contains("Phone"))
                            {
                                storageItem = sub;
                                break;
                            }
                        }
                        _currentFolder = storageItem.GetFolder;
                    }
                    else
                    {
                        _currentFolder = deviceFolder;
                    }

                    _sizeColumnIndex = -1;
                    for (int i = 0; i < 300; i++)
                    {
                        string header = _currentFolder.GetDetailsOf(null, i);
                        if (header.Equals("Size", StringComparison.OrdinalIgnoreCase)) { _sizeColumnIndex = i; break; }
                    }
                    if (_sizeColumnIndex == -1) _sizeColumnIndex = 1;
                    
                    RefreshExplorer();
                }
                else
                {
                    PathBox.Text = $"Device not ready. Check if USB file transfer is enabled.";
                }
            }
            catch (Exception ex)
            {
                PathBox.Text = "Hardware Access Error: " + ex.Message;
            }
        }

        private async void RefreshExplorer()
        {
            if (_currentFolder == null) return;

            Items.Clear();
            try { PathBox.Text = _currentFolder.Title; } catch { PathBox.Text = "Internal Storage"; }
            
            Items.Add(new FileItem { Name = "Reading device storage...", Icon = "🔄", Type = "System" });

            await Task.Run(() =>
            {
                var folderItems = new List<FileItem>();
                try
                {
                    var items = _currentFolder.Items();
                    foreach (dynamic item in items)
                    {
                        string name = "";
                        try { name = item.Name; } catch { continue; }
                        if (string.IsNullOrEmpty(name)) continue;

                        bool isFolder = false;
                        try { isFolder = item.IsFolder; } catch { }

                        long bytes = 0;
                        try { bytes = (long)item.Size; } catch { }
                        
                        if (bytes <= 0 && !isFolder)
                        {
                            try {
                                string sizeStr = _currentFolder.GetDetailsOf(item, _sizeColumnIndex);
                                bytes = ParseShellSize(sizeStr);
                            } catch { }
                        }

                        folderItems.Add(new FileItem
                        {
                            Name = name,
                            Type = item.Type ?? (isFolder ? "Folder" : "File"),
                            Size = bytes > 0 ? FormatSize(bytes) : (isFolder ? "" : "0 KB"),
                            IsFolder = isFolder,
                            Icon = isFolder ? "📁" : GetIcon(name),
                            ShellItem = item
                        });
                    }
                }
                catch (Exception ex)
                {
                    Dispatcher.Invoke(() => PathBox.Text = "Scan error: " + ex.Message);
                }

                Dispatcher.Invoke(() =>
                {
                    Items.Clear();
                    foreach (var fi in folderItems.OrderByDescending(x => x.IsFolder).ThenBy(x => x.Name))
                    {
                        Items.Add(fi);
                    }
                });
            });
        }

        private long ParseShellSize(string sizeStr)
        {
            if (string.IsNullOrWhiteSpace(sizeStr)) return 0;
            try
            {
                string clean = new string(sizeStr.Where(c => char.IsDigit(c) || c == '.' || c == ',').ToArray());
                if (string.IsNullOrEmpty(clean)) return 0;
                double val = double.Parse(clean.Replace(",", ""));
                string upper = sizeStr.ToUpper();
                if (upper.Contains("KB")) return (long)(val * 1024);
                if (upper.Contains("MB")) return (long)(val * 1024 * 1024);
                if (upper.Contains("GB")) return (long)(val * 1024 * 1024 * 1024);
                return (long)val;
            } catch { return 0; }
        }

        private void FileListView_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            if (FileListView.SelectedItem is FileItem item)
            {
                PreviewInfo.Text = $"Name: {item.Name}\nType: {item.Type}\nSize: {item.Size}";
                if (!item.IsFolder && item.ShellItem != null)
                {
                    string ext = Path.GetExtension(item.Name).ToLower();
                    if (new[] { ".jpg", ".jpeg", ".png", ".bmp" }.Contains(ext)) UpdatePreview(item);
                    else PreviewImage.Source = null;
                }
            }
        }

        private async void UpdatePreview(FileItem item)
        {
            try
            {
                string localFile = Path.Combine(_tempPath, item.Name);
                if (File.Exists(localFile)) File.Delete(localFile);
                await Task.Run(() => {
                    dynamic tempFolder = _shell.NameSpace(_tempPath);
                    tempFolder.CopyHere(item.ShellItem, 16); 
                });
                await Task.Delay(600);
                if (File.Exists(localFile))
                {
                    var bitmap = new BitmapImage();
                    bitmap.BeginInit();
                    bitmap.UriSource = new Uri(localFile);
                    bitmap.CacheOption = BitmapCacheOption.OnLoad;
                    bitmap.EndInit();
                    PreviewImage.Source = bitmap;
                }
            } catch { }
        }

        private string GetIcon(string name)
        {
            string ext = Path.GetExtension(name).ToLower();
            if (new[] { ".jpg", ".jpeg", ".png", ".gif" }.Contains(ext)) return "🖼️";
            if (new[] { ".mp3", ".wav", ".flac" }.Contains(ext)) return "🎵";
            if (new[] { ".mp4", ".avi", ".mkv" }.Contains(ext)) return "🎥";
            return "📄";
        }

        public string FormatSize(long size)
        {
            string[] units = { "B", "KB", "MB", "GB", "TB" };
            double dblSize = size;
            int i = 0;
            while (dblSize >= 1024 && i < units.Length - 1) { dblSize /= 1024; i++; }
            return $"{dblSize:F2} {units[i]}";
        }

        private void FileListView_MouseDoubleClick(object sender, MouseButtonEventArgs e)
        {
            if (FileListView.SelectedItem is FileItem selected && selected.IsFolder)
            {
                _navigationHistory.Push(_currentFolder);
                _currentFolder = selected.ShellItem.GetFolder;
                RefreshExplorer();
            }
        }

        private void BackClick(object sender, RoutedEventArgs e)
        {
            if (_navigationHistory.Count > 0)
            {
                _currentFolder = _navigationHistory.Pop();
                RefreshExplorer();
            }
        }

        private void RefreshClick(object sender, RoutedEventArgs e) => LoadRoot();

        private void CopyToPCClick(object sender, RoutedEventArgs e)
        {
            var selectedItems = FileListView.SelectedItems.Cast<FileItem>().ToList();
            if (!selectedItems.Any()) return;
            var dlg = new System.Windows.Forms.FolderBrowserDialog();
            if (dlg.ShowDialog() == System.Windows.Forms.DialogResult.OK)
            {
                string destPath = dlg.SelectedPath;
                Task.Run(() => {
                    dynamic destFolder = _shell.NameSpace(destPath);
                    foreach (var item in selectedItems) destFolder.CopyHere(item.ShellItem, 16);
                    Dispatcher.Invoke(() => System.Windows.MessageBox.Show("Files copied!"));
                });
            }
        }

        private void DeleteClick(object sender, RoutedEventArgs e)
        {
            var selectedItems = FileListView.SelectedItems.Cast<FileItem>().ToList();
            if (!selectedItems.Any()) return;
            if (System.Windows.MessageBox.Show($"Delete {selectedItems.Count} items?", "Confirm", MessageBoxButton.YesNo) == MessageBoxResult.Yes)
            {
                foreach (var item in selectedItems) try { item.ShellItem.InvokeVerb("delete"); } catch { }
                RefreshExplorer();
            }
        }

        private void FilterAllClick(object sender, RoutedEventArgs e) => LoadRoot();
        private void FilterPhotosClick(object sender, RoutedEventArgs e) => ApplyFilter(new[] { ".jpg", ".jpeg", ".png", ".bmp" });
        private void FilterMusicClick(object sender, RoutedEventArgs e) => ApplyFilter(new[] { ".mp3", ".wav", ".flac" });
        private void FilterVideosClick(object sender, RoutedEventArgs e) => ApplyFilter(new[] { ".mp4", ".avi", ".mkv" });

        private void ApplyFilter(string[] exts)
        {
            var filtered = Items.Where(x => x.IsFolder || exts.Contains(Path.GetExtension(x.Name).ToLower())).ToList();
            Items.Clear();
            foreach (var item in filtered) Items.Add(item);
        }
    }

    public class FileItem
    {
        public string Name { get; set; } = "";
        public string Type { get; set; } = "";
        public string Size { get; set; } = "";
        public bool IsFolder { get; set; }
        public string Icon { get; set; } = "";
        public dynamic ShellItem { get; set; }
    }
}