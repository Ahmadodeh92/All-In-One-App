using System;
using System.Windows;
using System.Windows.Media;
using AllInOneApp.WPF.Services;

namespace AllInOneApp.WPF.Views
{
    public partial class DashboardView : System.Windows.Controls.UserControl
    {
        public DashboardView()
        {
            InitializeComponent();
            Loaded += DashboardView_Loaded;
        }

        private async void DashboardView_Loaded(object sender, RoutedEventArgs e)
        {
            try 
            {
                var mainWindow = Window.GetWindow(this) as MainWindow;
                if (mainWindow != null)
                {
                    DeviceModelText.Text = mainWindow.SelectedDevice;
                }

                bool isAdb = await AdbHelper.IsAdbEnabled();
                
                Dispatcher.Invoke(() =>
                {
                    if (AdbStatusCircle == null || BtnInstallApk == null) return;
                    if (isAdb)
                    {
                        AdbStatusCircle.Fill = System.Windows.Media.Brushes.LimeGreen;
                        BtnInstallApk.IsEnabled = true;
                        var blue = System.Windows.Application.Current.FindResource("PrimaryBlue") as System.Windows.Media.Brush;
                        if (blue != null) BtnInstallApk.Background = blue;
                        BtnInstallApk.Foreground = System.Windows.Media.Brushes.White;
                    }
                    else
                    {
                        AdbStatusCircle.Fill = System.Windows.Media.Brushes.Red;
                        BtnInstallApk.IsEnabled = false;
                        BtnInstallApk.Background = System.Windows.Media.Brushes.LightGray;
                        BtnInstallApk.Foreground = System.Windows.Media.Brushes.Gray;
                    }
                });
            }
            catch { }
        }

        private async void BtnInstallApk_Click(object sender, RoutedEventArgs e)
        {
            BtnInstallApk.Content = "Installing...";
            BtnInstallApk.IsEnabled = false;
            bool success = await AdbHelper.InstallCompanionApp();
            if (success)
            {
                System.Windows.MessageBox.Show("Companion App Installed Successfully!");
                BtnInstallApk.Content = "Installed ✓";
            }
            else
            {
                System.Windows.MessageBox.Show("Installation Failed.");
                BtnInstallApk.Content = "Install Companion App";
                BtnInstallApk.IsEnabled = true;
            }
        }
    }
}
