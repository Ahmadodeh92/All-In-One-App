using System;
using System.Collections.Generic;
using System.Linq;
using System.Management;
using System.Threading.Tasks;

namespace AllInOneApp.WPF;

public class DeviceWatcher
{
    public delegate void DeviceChangeEventHandler(List<string> deviceNames);
    public event DeviceChangeEventHandler? DevicesChanged;

    private ManagementEventWatcher? _watcher;

    public DeviceWatcher()
    {
        InitializeWatcher();
    }

    private void InitializeWatcher()
    {
        // Listen for hardware change events in Windows
        var query = new WqlEventQuery("SELECT * FROM Win32_DeviceChangeEvent");
        _watcher = new ManagementEventWatcher(query);
        _watcher.EventArrived += (s, e) => Task.Run(() => ScanAndNotify());
    }

    public void Start()
    {
        _watcher?.Start();
        Task.Run(() => ScanAndNotify()); // Initial scan
    }

    public void Stop()
    {
        _watcher?.Stop();
    }

    public void ScanAndNotify()
    {
        var devices = GetConnectedPortableDevices();
        DevicesChanged?.Invoke(devices);
    }

    private List<string> GetConnectedPortableDevices()
    {
        var deviceNames = new List<string>();
        try
        {
            // Query for Portable Devices (MTP/PTP phones usually fall here)
            // ClassGuid for Portable Devices is {eec5ad98-8080-425f-922a-dabf3de3f69a}
            using var searcher = new ManagementObjectSearcher(
                "SELECT Name FROM Win32_PnPEntity WHERE ClassGuid = '{eec5ad98-8080-425f-922a-dabf3de3f69a}'");

            foreach (var device in searcher.Get())
            {
                var name = device["Name"]?.ToString();
                if (!string.IsNullOrEmpty(name))
                {
                    deviceNames.Add(name);
                }
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"Error scanning devices: {ex.Message}");
        }

        return deviceNames;
    }
}
