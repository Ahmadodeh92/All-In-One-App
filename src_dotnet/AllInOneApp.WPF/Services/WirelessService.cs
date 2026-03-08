using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using QRCoder;

namespace AllInOneApp.WPF.Services;

public class WirelessService
{
    public event Action<string> DeviceConnected;
    public string SessionToken { get; private set; }
    public string IpAddress { get; private set; }
    public int Port { get; private set; } = 8888;

    private TcpListener _listener;
    private bool _isRunning;

    public WirelessService()
    {
        IpAddress = GetLocalIPAddress();
        SessionToken = GenerateToken();
        StartServer();
    }

    private string GenerateToken()
    {
        return new Random().Next(100000, 999999).ToString();
    }

    public string GetLocalIPAddress()
    {
        try
        {
            using (Socket socket = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, 0))
            {
                socket.Connect("8.8.8.8", 65530);
                IPEndPoint endPoint = socket.LocalEndPoint as IPEndPoint;
                return endPoint.Address.ToString();
            }
        }
        catch
        {
            return "127.0.0.1";
        }
    }

    public BitmapImage GenerateSecureQRCode()
    {
        // Format: AIOM:IP:PORT:TOKEN
        string payload = $"AIOM:{IpAddress}:{Port}:{SessionToken}";
        
        using (QRCodeGenerator qrGenerator = new QRCodeGenerator())
        using (QRCodeData qrCodeData = qrGenerator.CreateQrCode(payload, QRCodeGenerator.ECCLevel.Q))
        using (QRCode qrCode = new QRCode(qrCodeData))
        using (Bitmap qrBitmap = qrCode.GetGraphic(20))
        {
            using (MemoryStream ms = new MemoryStream())
            {
                qrBitmap.Save(ms, System.Drawing.Imaging.ImageFormat.Png);
                ms.Position = 0;
                BitmapImage bitmapImage = new BitmapImage();
                bitmapImage.BeginInit();
                bitmapImage.CacheOption = BitmapCacheOption.OnLoad;
                bitmapImage.StreamSource = ms;
                bitmapImage.EndInit();
                bitmapImage.Freeze();
                return bitmapImage;
            }
        }
    }

    private async void StartServer()
    {
        try
        {
            _listener = new TcpListener(IPAddress.Parse(IpAddress), Port);
            _listener.Start();
            _isRunning = true;

            while (_isRunning)
            {
                TcpClient client = await _listener.AcceptTcpClientAsync();
                _ = HandleClientAsync(client);
            }
        }
        catch { }
    }

    private async Task HandleClientAsync(TcpClient client)
    {
        try
        {
            using (client)
            using (NetworkStream stream = client.GetStream())
            {
                byte[] buffer = new byte[1024];
                int bytesRead = await stream.ReadAsync(buffer, 0, buffer.Length);
                string message = Encoding.UTF8.GetString(buffer, 0, bytesRead).Trim();

                // Expecting message: "CONNECT:{TOKEN}:{DEVICE_NAME}"
                string[] parts = message.Split(':');
                if (parts.Length >= 3 && parts[0] == "CONNECT")
                {
                    string receivedToken = parts[1];
                    string deviceName = parts[2];

                    if (receivedToken == SessionToken)
                    {
                        // Secure handshake successful
                        string response = "OK";
                        byte[] responseBytes = Encoding.UTF8.GetBytes(response);
                        await stream.WriteAsync(responseBytes, 0, responseBytes.Length);
                        
                        DeviceConnected?.Invoke(deviceName + " (Wireless)");
                    }
                }
            }
        }
        catch { }
    }

    public void Stop()
    {
        _isRunning = false;
        _listener?.Stop();
    }
}
