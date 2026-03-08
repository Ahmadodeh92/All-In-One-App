using System.Windows.Controls;

namespace AllInOneApp.WPF.Views;

public partial class DeviceConnectedView : System.Windows.Controls.UserControl
{
    public DeviceConnectedView(string deviceName)
    {
        InitializeComponent();
        DeviceNameTxt.Text = deviceName;
    }
}
