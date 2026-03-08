using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Linq;

namespace AllInOneApp.WPF.Services;

public class AdbHelper
{
    private const string PACKAGE_NAME = "com.allinone.companion";

    private static string GetApkPath() 
    {
        string baseDir = AppDomain.CurrentDomain.BaseDirectory;
        return Path.Combine(baseDir, "Assets", "APK", "All-In-One-Companion.apk");
    }

    public static async Task<bool> IsAdbEnabled()
    {
        var output = await RunAdbCommandAsync("devices");
        return output.Contains("\tdevice");
    }

    public static async Task<bool> IsAppInstalled()
    {
        var output = await RunAdbCommandAsync($"shell pm list packages {PACKAGE_NAME}");
        return output.Contains(PACKAGE_NAME);
    }

    public static async Task<bool> InstallCompanionApp()
    {
        try
        {
            string apkPath = GetApkPath();
            if (!File.Exists(apkPath))
            {
                apkPath = Path.Combine(Directory.GetCurrentDirectory(), "Assets", "APK", "All-In-One-Companion.apk");
            }

            if (!File.Exists(apkPath)) return false; 

            var result = await RunAdbCommandAsync($"install -r \"{apkPath}\"");
            return result.Contains("Success");
        }
        catch { return false; }
    }

    public static async Task RestartAdbServerAsync()
    {
        await RunAdbCommandAsync("kill-server");
        await RunAdbCommandAsync("start-server");
    }

    public static async Task<string> RunAdbCommandAsync(string arguments)
    {
        return await Task.Run(() =>
        {
            try
            {
                var proc = new Process
                {
                    StartInfo = new ProcessStartInfo
                    {
                        FileName = "adb", 
                        Arguments = arguments,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                        UseShellExecute = false,
                        CreateNoWindow = true
                    }
                };
                proc.Start();
                string output = proc.StandardOutput.ReadToEnd();
                string error = proc.StandardError.ReadToEnd();
                proc.WaitForExit();

                if (!string.IsNullOrEmpty(error) && error.Contains("unauthorized"))
                    return "ERROR_UNAUTHORIZED";
                if (error.Contains("not found") || error.Contains("device offline") || error.Contains("no devices/emulators found"))
                    return "ERROR_DISCONNECTED";
                
                return string.IsNullOrEmpty(output) ? error : output;
            }
            catch (Exception ex)
            {
                if (ex.Message.Contains("system cannot find the file"))
                    return "ERROR_ADB_MISSING";
                return "Error: " + ex.Message;
            }
        });
    }

    public static async Task<byte[]?> RunAdbBinaryCommandAsync(string arguments)
    {
        return await Task.Run(() =>
        {
            try
            {
                var proc = new Process
                {
                    StartInfo = new ProcessStartInfo
                    {
                        FileName = "adb",
                        Arguments = arguments,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                        UseShellExecute = false,
                        CreateNoWindow = true
                    }
                };
                proc.Start();

                using var ms = new MemoryStream();
                proc.StandardOutput.BaseStream.CopyTo(ms);
                proc.WaitForExit();

                if (proc.ExitCode != 0) return null;
                return ms.ToArray();
            }
            catch { return null; }
        });
    }
}
