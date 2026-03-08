# All-In-One Device Manager (Pro Edition) - .NET WPF

## Project Standards
This project has transitioned to a professional .NET 9.0 WPF application. The standards below are locked and must be adhered to for all future modifications.

### Core Architecture
- **Language**: C# 13.0 / .NET 9.0
- **GUI Framework**: Windows Presentation Foundation (WPF) with XAML.
- **Project Location**: `src_dotnet/AllInOneApp.WPF/`
- **Main Entry**: `MainWindow.xaml` (Handles dynamic view swapping).

### UI/UX Standards (LOCKED)
- **Aesthetic**: Dr.Fone Inspired (Background: `#F3F4F6`, Sidebar: `White`, Accents: `#3B82F6` Primary Blue).
- **Navigation**: Sidebar-based layout with integrated device status at the bottom.
- **Connection Flow (ABSOLUTE FREEZE)**:
    1.  **Startup**: `ConnectDeviceView` (USB/Wireless tabs). **DO NOT ALTER.** This screen is the permanent standard.
    2.  **Handshake**: Instant Sidebar appearance + `DeviceConnectedView` (Success animation).
    3.  **Operational**: `DashboardView` (Device Overview) as default, followed by service-specific views.
- **Styling**: 12px corner radii, subtle drop shadows (`Opacity="0.05"`), and Segoe UI typography.

### Module Standards (ABSOLUTE FREEZE)
- **Android Manager**: 
    - **Logic**: Locked. Uses fuzzy device matching, automatic traversal of "Internal Storage" wrappers, and **Precision Size Calculation** (dynamic column discovery + MTP parsing).
    - **Features**: High-fidelity file listing with professional image previews and accurate file sizes (MB/GB).
- **App Manager**:
    - **Logic**: Locked. Uses `unzip -p` via ADB for ultra-fast icon extraction and refined naming logic that extracts the core application identity (e.g., "Mediafire" from "com.mediafire.android").
    - **Features**: Batch uninstallation with confirmation, precision split-APK size calculation, and real-time search filtering.
- **Contacts Manager**:
    - **Logic**: Locked. Performs deep recursive search for all `.vcf` files on device storage.
    - **Features**: Deduplication, interactive list selection (Name/Number), and selective VCF extraction to PC.
- **Backup & Restore**:
    - **Logic**: Locked. Uses precision scanning logic, dynamic column discovery, and category-based selection.
    - **Features**: Accurate size calculations (MB/GB) and live grand total updates.

## Stable State Status
**CURRENT STATE: STABLE & LOCKED.**
All primary modules (Startup, Android, App Manager, Contacts, Backup) have been verified as working perfectly and meeting all professional requirements. No further changes to existing interface or logic flow are permitted.

### Hardware Backend
- **Device Discovery**: WMI (`Win32_DeviceChangeEvent`) via `DeviceWatcher.cs`.
- **File Management**: Native `Shell32` Namespace and WPD (Windows Portable Devices) integration.
- **Wireless**: `WirelessService.cs` using `QRCoder`. Runs on **Port 8888** to avoid conflicts with ADB's default port (5555).
- **ADB Helper**: Optimized for raw binary transfers and automatic server recovery.

## Development Conventions
- **Asynchrony**: All hardware I/O, scanning, and file transfers MUST use `async/await` to ensure zero UI freezing.
- **Thread Safety**: UI updates from background scans must use `Dispatcher.Invoke`. Always check for null UI elements before updating.
- **Resource Safety**: Use `System.Windows.Application.Current.FindResource` for all global styles and colors to ensure reliable lookup during view swapping.
- **Data Integrity**: Prioritize native Windows drivers and Shell verification over simple file-path assumptions.
