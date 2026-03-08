using System;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;

namespace AllInOneApp.WPF.Views
{
    public partial class SettingsView : System.Windows.Controls.UserControl
    {
        private string _settingsPath = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AllInOneApp", "settings.json");

        public SettingsView()
        {
            InitializeComponent();
            LoadSettings();
        }

        private void LoadSettings()
        {
            try
            {
                if (File.Exists(_settingsPath))
                {
                    string json = File.ReadAllText(_settingsPath);
                    var settings = JsonSerializer.Deserialize<AppSettings>(json);
                    if (settings != null)
                    {
                        ChkAutoLaunch.IsChecked = settings.AutoLaunchOnConnect;
                        ChkMinToTray.IsChecked = settings.MinimizeToTray;
                    }
                }
            }
            catch { }
        }

        private void SaveSettings(object sender, RoutedEventArgs e)
        {
            if (!IsLoaded) return;

            try
            {
                var settings = new AppSettings
                {
                    AutoLaunchOnConnect = ChkAutoLaunch.IsChecked ?? false,
                    MinimizeToTray = ChkMinToTray.IsChecked ?? false
                };

                string dir = Path.GetDirectoryName(_settingsPath)!;
                if (!Directory.Exists(dir)) Directory.CreateDirectory(dir);

                string json = JsonSerializer.Serialize(settings);
                File.ReadAllText(_settingsPath); // Just a check
                File.WriteAllText(_settingsPath, json);
            }
            catch { }
        }
    }

    public class AppSettings
    {
        public bool AutoLaunchOnConnect { get; set; } = false;
        public bool MinimizeToTray { get; set; } = false;
    }
}
