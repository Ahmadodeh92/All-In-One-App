using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using AllInOneApp.WPF.Services;

namespace AllInOneApp.WPF.Views
{
    public partial class AppManagerView : System.Windows.Controls.UserControl
    {
        public ObservableCollection<AppItem> Apps { get; set; } = new ObservableCollection<AppItem>();
        private string _tempIconDir = Path.Combine(Path.GetTempPath(), "AllInOneAppIcons");

        public AppManagerView()
        {
            try
            {
                InitializeComponent();
                AppsList.ItemsSource = Apps;
                if (!Directory.Exists(_tempIconDir)) Directory.CreateDirectory(_tempIconDir);
                Loaded += async (s, e) => await LoadAppsAsync();
            }
            catch (Exception ex)
            {
                System.Windows.MessageBox.Show("UI Initialization Error: " + ex.Message);
            }
        }

        private void SearchBox_TextChanged(object sender, TextChangedEventArgs e)
        {
            string query = SearchBox.Text.ToLower();
            SearchPlaceholder.Visibility = string.IsNullOrEmpty(SearchBox.Text) ? Visibility.Visible : Visibility.Collapsed;

            var view = System.Windows.Data.CollectionViewSource.GetDefaultView(Apps);
            if (string.IsNullOrWhiteSpace(query))
            {
                view.Filter = null;
            }
            else
            {
                view.Filter = (obj) =>
                {
                    if (obj is AppItem item)
                    {
                        return item.Name.ToLower().Contains(query) || item.PackageId.ToLower().Contains(query);
                    }
                    return false;
                };
            }
        }

        private void SearchBox_GotFocus(object sender, RoutedEventArgs e) => SearchPlaceholder.Visibility = Visibility.Collapsed;
        private void SearchBox_LostFocus(object sender, RoutedEventArgs e) => SearchPlaceholder.Visibility = string.IsNullOrEmpty(SearchBox.Text) ? Visibility.Visible : Visibility.Collapsed;

        private async void RefreshAppsClick(object sender, RoutedEventArgs e) => await LoadAppsAsync();

        private async void FixConnectionClick(object sender, RoutedEventArgs e)
        {
            StatusText.Text = "Attempting Automatic Repair...";
            BtnFixConnection.IsEnabled = false;
            
            await AdbHelper.RestartAdbServerAsync();
            await Task.Delay(1500);
            
            bool isFixed = await AdbHelper.IsAdbEnabled();
            if (!isFixed)
            {
                System.Windows.MessageBox.Show("Please check the popup on your phone screen.", "Authorization Required");
            }
            
            BtnFixConnection.IsEnabled = true;
            await LoadAppsAsync();
        }

        private async Task LoadAppsAsync()
        {
            try
            {
                Apps.Clear();
                StatusText.Text = "Scanning user applications...";
                ActionProgress.Visibility = Visibility.Visible;
                BtnFixConnection.Visibility = Visibility.Collapsed;

                var output = await AdbHelper.RunAdbCommandAsync("shell pm list packages -3 -f");
                
                if (output.Contains("ERROR_UNAUTHORIZED") || output.Contains("unauthorized"))
                {
                    StatusText.Text = "Connection Error: Check phone authorization.";
                    BtnFixConnection.Visibility = Visibility.Visible;
                    ActionProgress.Visibility = Visibility.Collapsed;
                    return;
                }

                var lines = output.Split('\n').Where(l => l.StartsWith("package:")).ToList();
                foreach (var line in lines)
                {
                    int eqIndex = line.LastIndexOf('=');
                    if (eqIndex == -1) continue;

                    string pkg = line.Substring(eqIndex + 1).Trim();
                    string path = line.Substring(8, eqIndex - 8).Trim();

                    // Filter common system/bloatware prefixes if they slipped into -3
                    if (pkg.StartsWith("com.android.") || pkg.StartsWith("com.samsung.")) continue;

                    var app = new AppItem { Name = GetFriendlyName(pkg), PackageId = pkg, ApkPath = path };
                    Apps.Add(app);

                    _ = Task.Run(async () => {
                        var realName = await GetRealLabelAsync(pkg);
                        Dispatcher.Invoke(() => app.Name = realName);

                        var icon = await ExtractRealIcon(pkg, path);
                        if (icon != null) Dispatcher.Invoke(() => app.AppIcon = icon);

                        string size = await GetPrecisionSize(pkg);
                        Dispatcher.Invoke(() => app.Size = size);
                    });
                }

                StatusText.Text = $"Found {Apps.Count} applications.";
                ActionProgress.Visibility = Visibility.Collapsed;
            }
            catch { }
        }

        private async Task<string> GetRealLabelAsync(string pkg)
        {
            try
            {
                var cmdLabel = await AdbHelper.RunAdbCommandAsync($"shell cmd package get-app-label {pkg}");
                if (!string.IsNullOrEmpty(cmdLabel) && !cmdLabel.Contains("Error") && !cmdLabel.Contains("package:")) return cmdLabel.Trim();

                var dump = await AdbHelper.RunAdbCommandAsync($"shell \"dumpsys package {pkg} | grep -E 'label=|nonLocalizedLabel='\"");
                if (!string.IsNullOrEmpty(dump))
                {
                    foreach (var line in dump.Split('\n'))
                    {
                        if (line.Contains("="))
                        {
                            string val = line.Split('=')[1].Trim().Trim('"').Trim('\'');
                            if (!string.IsNullOrEmpty(val) && !val.StartsWith("0x")) return val;
                        }
                    }
                }
            } catch { }
            return GetFriendlyName(pkg);
        }

        private async Task<string> GetPrecisionSize(string pkg)
        {
            try
            {
                var pathOut = await AdbHelper.RunAdbCommandAsync($"shell pm path {pkg}");
                var paths = pathOut.Split('\n').Where(l => l.StartsWith("package:")).Select(l => l.Replace("package:", "").Trim()).ToList();
                long totalKb = 0;
                foreach (var path in paths)
                {
                    var duOut = await AdbHelper.RunAdbCommandAsync($"shell du -k \"{path}\"");
                    var parts = duOut.Split('\t');
                    if (parts.Length > 0 && long.TryParse(parts[0], out long kb)) totalKb += kb;
                }
                return FormatSize(totalKb * 1024);
            } catch { return "N/A"; }
        }

        private async Task<BitmapImage?> ExtractRealIcon(string pkg, string phoneApkPath)
        {
            string iconPath = Path.Combine(_tempIconDir, pkg + ".png");
            try
            {
                if (File.Exists(iconPath)) return LoadImage(iconPath);
                var bytes = await AdbHelper.RunAdbBinaryCommandAsync($"shell unzip -p \"{phoneApkPath}\" $(unzip -l \"{phoneApkPath}\" | grep -E 'ic_launcher|app_icon' | grep '.png' | sort -V | tail -1 | awk '{{print $4}}')");
                if (bytes != null && bytes.Length > 0)
                {
                    File.WriteAllBytes(iconPath, bytes);
                    return LoadImage(iconPath);
                }
            } catch { }
            return null;
        }

        private BitmapImage? LoadImage(string path)
        {
            try
            {
                var bitmap = new BitmapImage();
                bitmap.BeginInit();
                bitmap.UriSource = new Uri(path);
                bitmap.CacheOption = BitmapCacheOption.OnLoad;
                bitmap.EndInit();
                bitmap.Freeze();
                return bitmap;
            } catch { return null; }
        }

        private string GetFriendlyName(string pkg)
        {
            var parts = pkg.Split('.').ToList();
            string[] suffixes = { "android", "app", "mobile", "client", "phone", "google" };
            while (parts.Count > 1 && suffixes.Contains(parts.Last().ToLower())) parts.RemoveAt(parts.Count - 1);
            string[] prefixes = { "com", "org", "net" };
            if (parts.Count > 1 && prefixes.Contains(parts[0].ToLower())) parts.RemoveAt(0);
            string name = parts.Last();
            return char.ToUpper(name[0]) + name.Substring(1);
        }

        private string FormatSize(long size)
        {
            string[] units = { "B", "KB", "MB", "GB" };
            double dblSize = size;
            int i = 0;
            while (dblSize >= 1024 && i < units.Length - 1) { dblSize /= 1024; i++; }
            return $"{dblSize:F2} {units[i]}";
        }

        private void SelectAll_Checked(object sender, RoutedEventArgs e) { foreach (var app in Apps) app.IsSelected = true; AppsList.Items.Refresh(); }
        private void SelectAll_Unchecked(object sender, RoutedEventArgs e) { foreach (var app in Apps) app.IsSelected = false; AppsList.Items.Refresh(); }

        private async void UninstallSelectedClick(object sender, RoutedEventArgs e)
        {
            var selected = Apps.Where(a => a.IsSelected).ToList();
            if (!selected.Any()) return;
            foreach (var app in selected) await AdbHelper.RunAdbCommandAsync($"shell pm uninstall --user 0 {app.PackageId}");
            await LoadAppsAsync();
        }
    }

    public class AppItem : System.ComponentModel.INotifyPropertyChanged
    {
        private bool _isSelected;
        private string _name = "";
        private string _size = "Calculating...";
        private ImageSource? _appIcon;

        public bool IsSelected { get => _isSelected; set { _isSelected = value; OnPropertyChanged("IsSelected"); } }
        public string Name { get => _name; set { _name = value; OnPropertyChanged("Name"); } }
        public string PackageId { get; set; } = "";
        public string ApkPath { get; set; } = "";
        public string Size { get => _size; set { _size = value; OnPropertyChanged("Size"); } }
        public ImageSource AppIcon { get => _appIcon!; set { _appIcon = value; OnPropertyChanged("AppIcon"); } }

        public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
        protected void OnPropertyChanged(string name) => PropertyChanged?.Invoke(this, new System.ComponentModel.PropertyChangedEventArgs(name));
    }
}
