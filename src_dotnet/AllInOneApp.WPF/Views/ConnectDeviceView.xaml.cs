using System.Windows.Controls;
using System.Windows.Media.Imaging;
using AllInOneApp.WPF.Services;

namespace AllInOneApp.WPF.Views;

public partial class ConnectDeviceView : System.Windows.Controls.UserControl
{
    private WirelessService _wirelessService;

    public ConnectDeviceView(WirelessService service)
    {
        InitializeComponent();
        _wirelessService = service;
        LoadQrCode();
    }

    private void LoadQrCode()
    {
        string ip = _wirelessService.IpAddress;
        IpText.Text = $"Device IP: {ip} | Port: {_wirelessService.Port}";
        
        // Generate Secure QR Code
        QrImage.Source = _wirelessService.GenerateSecureQRCode();
    }
}
