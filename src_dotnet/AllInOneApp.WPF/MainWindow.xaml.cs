using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using AllInOneApp.WPF.Services;
using AllInOneApp.WPF.Views;

namespace AllInOneApp.WPF
{
    public partial class MainWindow : Window
    {
        private DeviceWatcher _deviceWatcher;
        private WirelessService _wirelessService; // New Wireless Service
        private string _currentDevice = "";
        private bool _hasUserNavigated = false;
        private System.Windows.Forms.NotifyIcon? _notifyIcon;
        private string _settingsPath = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AllInOneApp", "settings.json");
        
        public string SelectedDevice => _currentDevice;

        public MainWindow()
        {
            InitializeComponent();
            InitializeTrayIcon();
            
            // Initialize Wireless Listener early so it can be passed to views
            _wirelessService = new WirelessService();
            _wirelessService.DeviceConnected += OnWirelessDeviceConnected;

            RootContent.Content = new ConnectDeviceView(_wirelessService);

            // Initialize USB Watcher
            _deviceWatcher = new DeviceWatcher();
            _deviceWatcher.DevicesChanged += OnUsbDevicesChanged;

            Loaded += (s, e) => { _deviceWatcher.Start(); };
            
            StateChanged += MainWindow_StateChanged;
            Closing += MainWindow_Closing;
        }

        private void InitializeTrayIcon()
        {
            _notifyIcon = new System.Windows.Forms.NotifyIcon();
            _notifyIcon.Icon = System.Drawing.Icon.ExtractAssociatedIcon(System.Reflection.Assembly.GetExecutingAssembly().Location);
            _notifyIcon.Visible = true;
            _notifyIcon.Text = "All-In-One Device Manager";
            _notifyIcon.DoubleClick += (s, e) => ShowWindow();

            var contextMenu = new System.Windows.Forms.ContextMenuStrip();
            contextMenu.Items.Add("Show Application", null, (s, e) => ShowWindow());
            contextMenu.Items.Add("Exit", null, (s, e) => {
                _notifyIcon.Visible = false;
                System.Windows.Application.Current.Shutdown();
            });
            _notifyIcon.ContextMenuStrip = contextMenu;
        }

        private void ShowWindow()
        {
            this.Show();
            this.WindowState = WindowState.Normal;
            this.Activate();
        }

        private void MainWindow_StateChanged(object? sender, EventArgs e)
        {
            if (WindowState == WindowState.Minimized && GetSettings().MinimizeToTray)
            {
                this.Hide();
            }
        }

        private void MainWindow_Closing(object? sender, System.ComponentModel.CancelEventArgs e)
        {
            if (GetSettings().MinimizeToTray)
            {
                e.Cancel = true;
                this.Hide();
            }
            else
            {
                _notifyIcon!.Visible = false;
                _wirelessService.Stop();
                _deviceWatcher.Stop();
            }
        }

        private AppSettings GetSettings()
        {
            try
            {
                if (System.IO.File.Exists(_settingsPath))
                {
                    string json = System.IO.File.ReadAllText(_settingsPath);
                    return System.Text.Json.JsonSerializer.Deserialize<AppSettings>(json) ?? new AppSettings();
                }
            }
            catch { }
            return new AppSettings();
        }

        private void OnWirelessDeviceConnected(string deviceName)
        {
            Dispatcher.Invoke(() => {
                HandleDeviceConnection(deviceName);
                if (GetSettings().AutoLaunchOnConnect) ShowWindow();
            });
        }

        private bool _hasPromptedForApk = false; // Flag to ensure user is only asked once

        private async void OnUsbDevicesChanged(List<string> devices)
        {
            await Dispatcher.InvokeAsync(async () =>
            {
                if (devices.Any())
                {
                    string deviceName = devices.First();
                    HandleDeviceConnection(deviceName);
                    if (GetSettings().AutoLaunchOnConnect) ShowWindow();
                }
                else
                {
                    if (!string.IsNullOrEmpty(_currentDevice) && !_currentDevice.Contains("(Wireless)"))
                    {
                        _currentDevice = "";
                        _hasUserNavigated = false;
                        RootContent.Content = new ConnectDeviceView(_wirelessService);
                    }
                }
            });
        }

        private async Task CheckAndInstallCompanionApp()
        {
            bool isInstalled = await AdbHelper.IsAppInstalled();
            if (!isInstalled)
            {
                var result = System.Windows.MessageBox.Show(
                    "Wireless features require the 'All-In-One Companion' app on your phone.\n\n" +
                    "Would you like to install it now?\n\n" +
                    "IMPORTANT: Ensure 'USB Debugging' is ENABLED in your phone's Developer Options.",
                    "Enable Wireless Transfer",
                    MessageBoxButton.YesNo,
                    MessageBoxImage.Information
                );

                if (result == MessageBoxResult.Yes)
                {
                    bool success = await AdbHelper.InstallCompanionApp();
                    if (success) System.Windows.MessageBox.Show("Companion App Installed Successfully!");
                    else System.Windows.MessageBox.Show("Installation Failed.\n\n1. Check if 'USB Debugging' is enabled.\n2. Ensure the phone screen is UNLOCKED and you accept any prompts on the device.");
                }
            }
        }

        private async void HandleDeviceConnection(string newDevice)
        {
            try 
            {
                if (_currentDevice != newDevice)
                {
                    _currentDevice = newDevice;
                    _hasUserNavigated = false; 

                    // 1. Instantly show Sidebar + Success Animation on the right
                    var contentHost = LoadMainLayoutWithSuccess(newDevice);

                    // 2. Wait 2 seconds for the animation
                    await Task.Delay(2000);
                    
                    // 3. Only switch to Dashboard if the user HASN'T clicked anything else yet
                    if (!_hasUserNavigated)
                    {
                        contentHost.Content = new DashboardView();
                    }
                }
            }
            catch (Exception ex)
            {
                System.Diagnostics.Debug.WriteLine("Connection Handler Error: " + ex.Message);
            }
        }

        private ContentControl LoadMainLayoutWithSuccess(string deviceName)
        {
            var grid = new Grid();
            grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(260) });
            grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });

            var contentHost = new ContentControl();
            contentHost.Content = new DeviceConnectedView(deviceName);
            Grid.SetColumn(contentHost, 1);

            var sidebar = CreateSidebar(deviceName);
            if (sidebar != null)
            {
                Grid.SetColumn(sidebar, 0);
                grid.Children.Add(sidebar);

                foreach (var btn in FindVisualChildren<System.Windows.Controls.Button>(sidebar))
                {
                    btn.Click += (s, e) =>
                    {
                        if (s is System.Windows.Controls.Button b && b.Tag is string tag)
                        {
                            _hasUserNavigated = true; 
                            contentHost.Content = tag switch
                            {
                                "Dashboard" => new DashboardView(),
                                "Android" => new AndroidManagerView(),
                                "AppManager" => new AppManagerView(),
                                "Backup" => new BackupRestoreView(),
                                "Contacts" => new ContactsManagerView(),
                                _ => new DashboardView()
                            };
                        }
                    };
                }
            }

            grid.Children.Add(contentHost);

            RootContent.Content = grid;
            return contentHost;
        }

        private Border CreateSidebar(string deviceName)
        {
            var border = new Border
            {
                Background = (System.Windows.Media.Brush)System.Windows.Application.Current.FindResource("SidebarBg"),
                BorderBrush = new System.Windows.Media.SolidColorBrush(System.Windows.Media.Color.FromRgb(229, 231, 235)),
                BorderThickness = new Thickness(0, 0, 1, 0)
            };

            var stack = new StackPanel { Margin = new Thickness(20) };

            var logoStack = new StackPanel { Orientation = System.Windows.Controls.Orientation.Horizontal, Margin = new Thickness(0, 0, 0, 40) };
            logoStack.Children.Add(new TextBlock { Text = "📱", FontSize = 24, Margin = new Thickness(0, 0, 10, 0) });
            logoStack.Children.Add(new TextBlock { 
                Text = "All-In-One", 
                FontSize = 20, 
                FontWeight = FontWeights.Bold, 
                Foreground = (System.Windows.Media.Brush)System.Windows.Application.Current.FindResource("PrimaryBlue"), 
                VerticalAlignment = VerticalAlignment.Center 
            });
            stack.Children.Add(logoStack);

            stack.Children.Add(CreateNavButton("🏠 Dashboard", "Dashboard"));
            stack.Children.Add(CreateNavButton("🤖 Android Manager", "Android"));
            stack.Children.Add(CreateNavButton("📱 App Manager", "AppManager"));
            stack.Children.Add(CreateNavButton("💾 Backup & Restore", "Backup"));
            stack.Children.Add(CreateNavButton("👤 Contacts Manager", "Contacts"));

            // Spacer to push settings to the bottom
            stack.Children.Add(new Border { Height = 20 });
            stack.Children.Add(CreateNavButton("⚙️ Settings", "Settings"));

            var statusBorder = new Border {
                Background = new System.Windows.Media.SolidColorBrush(System.Windows.Media.Color.FromRgb(249, 250, 251)),
                CornerRadius = new CornerRadius(8),
                Padding = new Thickness(15),
                Margin = new Thickness(0, 40, 0, 0)
            };
            var statusStack = new StackPanel();
            statusStack.Children.Add(new TextBlock { Text = "Connected Device", FontSize = 12, Foreground = (System.Windows.Media.Brush)System.Windows.Application.Current.FindResource("TextMuted"), FontWeight = FontWeights.Bold });
            
            var nameStack = new StackPanel { Orientation = System.Windows.Controls.Orientation.Horizontal, Margin = new Thickness(0, 10, 0, 0) };
            nameStack.Children.Add(new Ellipse { Width = 10, Height = 10, Fill = new System.Windows.Media.SolidColorBrush(System.Windows.Media.Color.FromRgb(16, 185, 129)), Margin = new Thickness(0, 0, 10, 0) });
            nameStack.Children.Add(new TextBlock { Text = deviceName, FontSize = 14, FontWeight = FontWeights.SemiBold });
            statusStack.Children.Add(nameStack);

            statusBorder.Child = statusStack;
            stack.Children.Add(statusBorder);

            border.Child = stack;
            return border;
        }

        private System.Windows.Controls.Button CreateNavButton(string text, string tag)
        {
            return new System.Windows.Controls.Button
            {
                Content = text,
                Tag = tag,
                Style = (Style)System.Windows.Application.Current.FindResource("SidebarButton"),
                Margin = new Thickness(0, 0, 0, 5)
            };
        }

        private static IEnumerable<T> FindVisualChildren<T>(DependencyObject depObj) where T : DependencyObject
        {
            if (depObj == null) yield break;
            for (int i = 0; i < VisualTreeHelper.GetChildrenCount(depObj); i++)
            {
                DependencyObject child = VisualTreeHelper.GetChild(depObj, i);
                if (child is T t) yield return t;
                foreach (T childOfChild in FindVisualChildren<T>(child)) yield return childOfChild;
            }
        }
    }
}
