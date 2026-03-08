using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;

namespace AllInOneApp.WPF.Views
{
    public partial class ContactsManagerView : System.Windows.Controls.UserControl
    {
        public ObservableCollection<ContactItem> Contacts { get; set; } = new ObservableCollection<ContactItem>();
        private dynamic _shell;

        public ContactsManagerView()
        {
            InitializeComponent();
            ContactsList.ItemsSource = Contacts;
            try
            {
                Type shellType = Type.GetTypeFromProgID("Shell.Application");
                _shell = Activator.CreateInstance(shellType);
            }
            catch { }
        }

        private async void SearchPhoneClick(object sender, RoutedEventArgs e)
        {
            var mainWindow = Window.GetWindow(this) as MainWindow;
            string deviceName = mainWindow?.SelectedDevice ?? "";
            if (string.IsNullOrEmpty(deviceName))
            {
                System.Windows.MessageBox.Show("Please connect your device first.");
                return;
            }

            Contacts.Clear();
            SearchStatusText.Text = "Scanning device for contacts...";
            SearchProgress.Visibility = Visibility.Visible;

            await Task.Run(() =>
            {
                dynamic computer = _shell.NameSpace(17);
                dynamic storageRoot = null;

                foreach (dynamic item in computer.Items())
                {
                    if (item.Name.Contains(deviceName, StringComparison.OrdinalIgnoreCase) || 
                        deviceName.Contains(item.Name, StringComparison.OrdinalIgnoreCase))
                    {
                        dynamic deviceFolder = item.GetFolder;
                        // Drill down to Internal Storage
                        if (deviceFolder.Items().Count > 0)
                        {
                            storageRoot = deviceFolder.Items().Item(0).GetFolder;
                        }
                        else
                        {
                            storageRoot = deviceFolder;
                        }
                        break;
                    }
                }

                if (storageRoot == null) return;

                // 1. Find all VCF files on the device
                List<dynamic> vcfFiles = new List<dynamic>();
                FindAllVcfs(storageRoot, 3, vcfFiles);

                if (vcfFiles.Any())
                {
                    var allContacts = new List<ContactItem>();
                    string tempDir = Path.Combine(Path.GetTempPath(), "AllInOneContacts");
                    if (!Directory.Exists(tempDir)) Directory.CreateDirectory(tempDir);

                    foreach (var vcfItem in vcfFiles)
                    {
                        string localPath = Path.Combine(tempDir, vcfItem.Name);
                        if (File.Exists(localPath)) File.Delete(localPath);

                        dynamic shellTemp = _shell.NameSpace(tempDir);
                        shellTemp.CopyHere(vcfItem, 16);
                        
                        // Buffer wait
                        System.Threading.Thread.Sleep(1000);

                        if (File.Exists(localPath))
                        {
                            allContacts.AddRange(ParseVcf(localPath));
                        }
                    }

                    // Deduplicate by Name + Number and Sort
                    var uniqueList = allContacts
                        .GroupBy(c => new { c.Name, c.Phone })
                        .Select(g => g.First())
                        .OrderBy(c => c.Name)
                        .ToList();

                    Dispatcher.Invoke(() =>
                    {
                        foreach (var c in uniqueList) Contacts.Add(c);
                        SearchStatusText.Text = $"Search Complete. Found {uniqueList.Count} contacts.";
                    });
                }
                else
                {
                    Dispatcher.Invoke(() => SearchStatusText.Text = "No contacts found in device storage.");
                }
            });

            SearchProgress.Visibility = Visibility.Collapsed;
        }

        private void FindAllVcfs(dynamic folder, int depth, List<dynamic> results)
        {
            if (depth <= 0) return;
            try
            {
                foreach (dynamic item in folder.Items())
                {
                    if (item.IsFolder)
                    {
                        string n = item.Name.ToLower();
                        if (n.StartsWith(".") || n == "android") continue; // Optimization
                        FindAllVcfs(item.GetFolder, depth - 1, results);
                    }
                    else if (item.Name.ToLower().EndsWith(".vcf"))
                    {
                        results.Add(item);
                    }
                }
            }
            catch { }
        }

        private List<ContactItem> ParseVcf(string path)
        {
            var list = new List<ContactItem>();
            try
            {
                var lines = File.ReadAllLines(path);
                ContactItem current = null;
                foreach (var line in lines)
                {
                    if (line.StartsWith("BEGIN:VCARD")) current = new ContactItem();
                    else if (line.StartsWith("FN:") && current != null) current.Name = line.Substring(3).Trim();
                    else if (line.StartsWith("TEL") && current != null)
                    {
                        int colon = line.IndexOf(':');
                        if (colon != -1) current.Phone = line.Substring(colon + 1).Trim();
                    }
                    else if (line.StartsWith("END:VCARD") && current != null)
                    {
                        if (!string.IsNullOrEmpty(current.Name)) list.Add(current);
                        current = null;
                    }
                }
            }
            catch { }
            return list;
        }

        private void SelectAll_Checked(object sender, RoutedEventArgs e)
        {
            foreach (var c in Contacts) c.IsSelected = true;
            ContactsList.Items.Refresh();
        }

        private void SelectAll_Unchecked(object sender, RoutedEventArgs e)
        {
            foreach (var c in Contacts) c.IsSelected = false;
            ContactsList.Items.Refresh();
        }

        private void ExportSelectedClick(object sender, RoutedEventArgs e)
        {
            var selected = Contacts.Where(x => x.IsSelected).ToList();
            if (!selected.Any())
            {
                System.Windows.MessageBox.Show("Please select contacts to backup.");
                return;
            }

            var saveDlg = new Microsoft.Win32.SaveFileDialog { Filter = "VCF Files (*.vcf)|*.vcf", FileName = "DeviceContactsBackup.vcf" };
            if (saveDlg.ShowDialog() == true)
            {
                var sb = new StringBuilder();
                foreach (var c in selected)
                {
                    sb.AppendLine("BEGIN:VCARD\nVERSION:3.0");
                    sb.AppendLine($"FN:{c.Name}\nTEL;TYPE=CELL:{c.Phone}\nEND:VCARD");
                }
                File.WriteAllText(saveDlg.FileName, sb.ToString());
                System.Windows.MessageBox.Show($"Exported {selected.Count} contacts successfully!");
            }
        }
    }

    public class ContactItem : System.ComponentModel.INotifyPropertyChanged
    {
        private bool _isSelected;
        public bool IsSelected { get => _isSelected; set { _isSelected = value; OnPropertyChanged("IsSelected"); } }
        public string Name { get; set; } = "";
        public string Phone { get; set; } = "";
        public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
        protected void OnPropertyChanged(string name) => PropertyChanged?.Invoke(this, new System.ComponentModel.PropertyChangedEventArgs(name));
    }
}