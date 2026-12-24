// PDF Library for Windows: the window around the program, and the reader for scanned pages.
// It uses the Edge engine and the text recognition that come with Windows; Python and the PDF tools are in the folders beside it.
//   "PDF Library.exe" [file.pdf]
//   "PDF Library.exe" --read <pdf> <page> [page …]     one line of JSON per page, as mac/readscan.swift does
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Pipes;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

static class Program
{
    public const string Title = "PDF Library";
    public static readonly string Here = AppDomain.CurrentDomain.BaseDirectory;
    public static readonly string Data = Environment.GetEnvironmentVariable("PDFLIB_DATA")
        ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), Title);

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length > 2 && args[0] == "--read") return Reader.Run(args);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string name = "PDFLibrary-" + Environment.UserName;
        using (var one = new Mutex(true, @"Local\" + name, out bool first))
        {
            if (!first)                                     // it is open already: hand over the file and leave
            {
                try
                {
                    using (var pipe = new NamedPipeClientStream(".", name, PipeDirection.Out))
                    {
                        pipe.Connect(3000);
                        using (var w = new StreamWriter(pipe, new UTF8Encoding(false))) w.WriteLine(args.FirstOrDefault() ?? "");
                    }
                }
                catch (Exception) { }
                return 0;
            }
            Application.Run(new MainWindow(name, args.FirstOrDefault()));
            GC.KeepAlive(one);
        }
        return 0;
    }
}

sealed class MainWindow : Form
{
    readonly WebView2 web = new WebView2 { Dock = DockStyle.Fill };
    readonly string token = Guid.NewGuid().ToString(), pipeName;
    readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
    readonly Job job = new Job();
    Process server;
    int port, restarts;
    bool ready, leaving, moving, asking, again;
    string waiting, current = "";
    readonly List<ToolStripMenuItem> needPdf = new List<ToolStripMenuItem>();
    string Settings => Path.Combine(Program.Data, "config.json");
    string WindowFile => Path.Combine(Program.Data, "window.txt");
    string Base => "http://127.0.0.1:" + port + "/";

    public MainWindow(string pipe, string file)
    {
        pipeName = pipe;
        if (!string.IsNullOrEmpty(file)) waiting = Path.GetFullPath(file);
        Text = Program.Title;
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch (Exception) { }
        AutoScaleMode = AutoScaleMode.Dpi;
        MinimumSize = new Size(1000, 600);
        StartPosition = FormStartPosition.CenterScreen;
        var room = Screen.PrimaryScreen.WorkingArea;
        Size = new Size(Math.Max(1000, Math.Min(1440, room.Width * 94 / 100)), Math.Min(920, room.Height * 94 / 100));
        RestorePlace();
        Controls.Add(web);
        BuildMenu();
        Load += async (s, e) => await Begin();
    }

    // ---------------------------------------------------------------- starting
    async Task Begin()
    {
        Directory.CreateDirectory(Program.Data);
        try
        {
            var env = await CoreWebView2Environment.CreateAsync(null, Path.Combine(Program.Data, "browser"));
            await web.EnsureCoreWebView2Async(env);
        }
        catch (Exception e)
        {
            var a = MessageBox.Show(this, "PDF Library needs Microsoft's WebView2, which most Windows computers already have.\n\nOpen Microsoft's download page now?\n\n(" + e.Message + ")", Text, MessageBoxButtons.YesNo, MessageBoxIcon.Information);
            if (a == DialogResult.Yes) Open("https://developer.microsoft.com/microsoft-edge/webview2/consumer/");
            leaving = true; Close(); return;
        }
        var s = web.CoreWebView2.Settings;
        s.AreBrowserAcceleratorKeysEnabled = false; s.IsZoomControlEnabled = false; s.IsPinchZoomEnabled = false; s.IsStatusBarEnabled = false; s.AreDevToolsEnabled = false; s.IsSwipeNavigationEnabled = false;
        await web.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync(      // the page speaks to a Mac window or to this one in the same words
            "window.webkit = { messageHandlers: { doc: { postMessage: (m) => chrome.webview.postMessage(JSON.stringify(m)) } } };");
        web.CoreWebView2.WebMessageReceived += (o, e) => { try { Heard(e.TryGetWebMessageAsString()); } catch (Exception) { } };
        web.CoreWebView2.NewWindowRequested += (o, e) => { e.Handled = true; Open(e.Uri); };
        web.CoreWebView2.NavigationStarting += (o, e) => { if (!e.Uri.StartsWith(Base) && !e.Uri.StartsWith("about:")) { e.Cancel = true; Open(e.Uri); } };
        web.CoreWebView2.NavigationCompleted += async (o, e) => await WhenReady();
        web.CoreWebView2.ProcessFailed += (o, e) => { if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) BeginInvoke((Action)(() => { ready = false; if (waiting == null && current != "") { waiting = current; again = true; } web.Reload(); })); };

        port = FreePort();
        if (!File.Exists(Settings))
        {
            var folder = Environment.GetEnvironmentVariable("PDFLIB_PICK") ?? AskForFolder();
            if (folder != null) UseFolder(folder);
        }
        new Thread(Listen) { IsBackground = true }.Start();
        if (StartServer()) await WaitForServer();
    }

    static int FreePort()
    {
        for (int p = 8766; p < 8791; p++)
        {
            var l = new TcpListener(IPAddress.Loopback, p) { ExclusiveAddressUse = true };
            try { l.Start(); l.Stop(); return p; } catch (SocketException) { }
        }
        return 8766;
    }

    bool StartServer()
    {
        var p = new Process { EnableRaisingEvents = true, StartInfo = new ProcessStartInfo(Path.Combine(Program.Here, "python", "python.exe"),
            "\"" + Path.Combine(Program.Here, "app", "server.py") + "\" --port " + port + " --data \"" + Program.Data + "\" --no-browser --watch-stdin")
            { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, WorkingDirectory = Program.Here } };
        var env = p.StartInfo.EnvironmentVariables;
        env["PDFLIB_TOKEN"] = token;
        env["PDFLIB_TOOLS"] = Path.Combine(Program.Here, "poppler");
        env["PDFLIB_READSCAN"] = Application.ExecutablePath;
        env["PYTHONDONTWRITEBYTECODE"] = "1"; env["PYTHONUTF8"] = "1"; env["PYTHONNOUSERSITE"] = "1";
        env.Remove("PYTHONHOME"); env.Remove("PYTHONPATH");
        p.Exited += (o, e) => { try { BeginInvoke((Action)Stopped); } catch (Exception) { } };
        try { p.Start(); } catch (Exception e) { Fail("The search engine couldn't start: " + e.Message); return false; }
        job.Add(p);
        server = p;
        return true;
    }

    async void Stopped()                                    // if it ever stops by itself, start it again on the same address
    {
        if (moving) { moving = false; if (StartServer()) await WaitForServer(); return; }
        if (leaving || !ready || restarts++ >= 5) return;
        await Task.Delay(500);
        if (leaving || !StartServer()) return;
        await Task.Delay(1500);
        if (ready && waiting == null && current != "") { waiting = current; again = true; await Flush(); }
    }

    async Task WaitForServer()
    {
        for (int i = 0; i < 240 && !leaving; i++)
        {
            if (server.HasExited) break;
            try
            {
                var rq = WebRequest.CreateHttp(Base + "api/status"); rq.Timeout = 2000; rq.Proxy = null;
                using (await rq.GetResponseAsync()) { web.CoreWebView2.Navigate(Base); return; }
            }
            catch (WebException) { await Task.Delay(150); }
        }
        if (!leaving) Fail("The search engine didn't start. Close PDF Library and open it again.");
    }

    async Task WhenReady()
    {
        for (int i = 0; i < 300 && !leaving; i++)
        {
            if (await web.CoreWebView2.ExecuteScriptAsync("window.appReady === true") == "true") { ready = true; await Flush(); Test(); return; }
            await Task.Delay(100);
        }
    }

    void Fail(string text) { if (Environment.GetEnvironmentVariable("PDFLIB_SCRIPT") != null) { Console.Error.WriteLine(text); Environment.Exit(3); } MessageBox.Show(this, text, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning); }

    // ---------------------------------------------------------------- PDFs from Explorer
    void Listen()
    {
        while (!leaving)
        {
            try
            {
                using (var pipe = new NamedPipeServerStream(pipeName, PipeDirection.In))
                {
                    pipe.WaitForConnection();
                    using (var r = new StreamReader(pipe, Encoding.UTF8))
                    {
                        var file = r.ReadLine();
                        BeginInvoke((Action)(async () =>
                        {
                            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
                            Activate();
                            if (!string.IsNullOrEmpty(file)) { waiting = Path.GetFullPath(file); await Flush(); }
                        }));
                    }
                }
            }
            catch (Exception) { Thread.Sleep(300); }
        }
    }

    async Task Flush()
    {
        if (!ready || waiting == null) return;
        string file = waiting, fresh = again ? "true" : "false";
        waiting = null; again = false;
        try
        {
            var rq = WebRequest.CreateHttp(Base + "api/external"); rq.Method = "POST"; rq.Headers["X-Token"] = token; rq.Proxy = null;
            var body = Encoding.UTF8.GetBytes(json.Serialize(new { path = file }));
            using (var o = await rq.GetRequestStreamAsync()) o.Write(body, 0, body.Length);
            using (var a = await rq.GetResponseAsync()) using (var r = new StreamReader(a.GetResponseStream(), Encoding.UTF8))
                await web.CoreWebView2.ExecuteScriptAsync("window.openFromFinder(" + await r.ReadToEndAsync() + ", " + fresh + "); null");
        }
        catch (WebException) { Fail("“" + Path.GetFileName(file) + "” couldn't be opened. Check that it is a PDF."); }
    }

    // ---------------------------------------------------------------- what the page says
    void Heard(string text)
    {
        var m = json.Deserialize<Dictionary<string, object>>(text);
        if (m.TryGetValue("open", out object link)) { Open(link as string); return; }
        if (m.TryGetValue("copy", out object words)) { try { Clipboard.SetDataObject(words as string ?? "", true, 5, 60); } catch (ExternalException) { } return; }
        if (m.TryGetValue("saved", out object left)) { GoAway(Convert.ToInt32(left)); return; }
        current = m.TryGetValue("path", out object p) ? p as string ?? "" : "";
        Text = m.TryGetValue("title", out object t) ? t as string ?? Program.Title : Program.Title;
        foreach (var i in needPdf) i.Enabled = current != "";
    }

    static void Open(string link)                           // only http and https, in the normal browser
    {
        if (Uri.TryCreate(link, UriKind.Absolute, out Uri u) && (u.Scheme == "http" || u.Scheme == "https"))
            try { Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true }); } catch (Exception) { }
    }

    // ---------------------------------------------------------------- the folder with the PDFs
    string AskForFolder()
    {
        return FolderDialog.Ask(Handle, "Which folder holds your PDFs?", Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments));
    }

    bool UseFolder(string folder)
    {
        var now = new Dictionary<string, object>();
        try { now = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(Settings, Encoding.UTF8)) ?? now; } catch (Exception) { }
        if (now.TryGetValue("library", out object old) && old as string == folder) return false;
        now["library"] = folder;
        now.Remove("inbox");                                // new PDFs were being copied into the folder used until now
        try { File.WriteAllText(Settings + ".part", json.Serialize(now), new UTF8Encoding(false)); if (File.Exists(Settings)) File.Delete(Settings); File.Move(Settings + ".part", Settings); }
        catch (Exception e) { Fail("The folder couldn't be remembered: " + e.Message); return false; }
        return true;
    }

    void ChooseFolder()
    {
        if (!ready) return;
        var folder = AskForFolder();
        if (folder == null) return;
        moveTo = folder;
        AskSaved();
    }
    string moveTo;

    // ---------------------------------------------------------------- menu
    void Page(string script) { if (ready) { web.Focus(); var _ = web.CoreWebView2.ExecuteScriptAsync(script + "; null"); } }

    void BuildMenu()
    {
        var bar = new MenuStrip { Dock = DockStyle.Top, BackColor = SystemColors.Window, Padding = new Padding(6, 3, 0, 3) };
        ToolStripMenuItem Item(string text, Action run, string keys = "", bool pdf = false)
        {
            var i = new ToolStripMenuItem(text, null, (s, e) => run()) { ShortcutKeyDisplayString = keys, Enabled = !pdf };
            if (pdf) needPdf.Add(i);
            return i;
        }
        ToolStripMenuItem Menu(string text, params ToolStripItem[] items) { var m = new ToolStripMenuItem(text); m.DropDownItems.AddRange(items); bar.Items.Add(m); return m; }
        Menu("&File", Item("&Open…", OpenFile), Item("Open in &Edge (to print)", () => InEdge(current), "", true),
            Item("Show in E&xplorer", () => Process.Start("explorer.exe", "/select,\"" + current + "\""), "", true), new ToolStripSeparator(),
            Item("Choose PDF &Folder…", ChooseFolder), new ToolStripSeparator(), Item("E&xit", Close, "Alt+F4"));
        Menu("&Edit", Item("&Undo", () => Page("window.editCommand?.('undo')"), "Ctrl+Z"), Item("&Redo", () => Page("window.editCommand?.('redo')"), "Ctrl+Shift+Z"));
        Menu("&View", Item("Zoom &In", () => Page("window.zoomCommand?.('in')"), "Ctrl++", true), Item("Zoom &Out", () => Page("window.zoomCommand?.('out')"), "Ctrl+-", true),
            Item("&Fit to Window", () => Page("window.zoomCommand?.('fit')"), "Ctrl+0", true), Item("&Actual Size", () => Page("window.zoomCommand?.('actual')"), "Ctrl+1", true), new ToolStripSeparator(),
            Item("Go &Back", () => Page("window.goBack?.()"), "Ctrl+[", true), Item("Show or Hide &Sidebar", () => Page("window.toggleSide?.()"), "Ctrl+\\"),
            Item("&Refresh Library", () => Page("window.refreshLibrary?.()")));
        MainMenuStrip = bar;
        Controls.Add(bar);
    }

    async void OpenFile()
    {
        using (var d = new OpenFileDialog { Filter = "PDF|*.pdf" }) if (d.ShowDialog(this) == DialogResult.OK) { waiting = d.FileName; await Flush(); }
    }

    static void InEdge(string file)
    {
        try { Process.Start(new ProcessStartInfo("msedge.exe", "\"" + new Uri(file).AbsoluteUri + "\"") { UseShellExecute = true }); } catch (Exception) { }
    }

    // ---------------------------------------------------------------- leaving: the last words typed in a note are saved first
    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (!leaving && ready && e.CloseReason != CloseReason.WindowsShutDown) { e.Cancel = true; AskSaved(); return; }
        leaving = true;
        KeepPlace();
        if (server != null && !server.HasExited)            // the server makes a last backup, then stops
        {
            try { server.StandardInput.Close(); if (!server.WaitForExit(5000)) server.Kill(); } catch (Exception) { }
        }
        job.Dispose();
        base.OnFormClosing(e);
    }

    async void AskSaved()
    {
        if (asking) return;
        asking = true;
        await web.CoreWebView2.ExecuteScriptAsync("window.saveNow().then((n) => webkit.messageHandlers.doc.postMessage({ saved: n || 0 }), () => webkit.messageHandlers.doc.postMessage({ saved: 1 })); null");
        await Task.Delay(4000);
        if (asking) GoAway(1);
    }

    void GoAway(int unsaved)
    {
        if (!asking) return;
        asking = false;
        if (moveTo != null)
        {
            var folder = moveTo; moveTo = null;
            if (unsaved > 0) { Fail("A note isn't saved yet, so the folder wasn't changed. Try again in a moment."); return; }
            if (!UseFolder(folder)) return;
            moving = true; ready = false; current = "";
            try { server.StandardInput.Close(); } catch (Exception) { }
            return;
        }
        if (unsaved > 0)
        {
            var a = MessageBox.Show(this, (unsaved == 1 ? "One highlight or note isn't saved yet." : unsaved + " highlights or notes aren't saved yet.") + "\n\nQuit anyway?", Text, MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2);
            if (a != DialogResult.Yes) return;
        }
        leaving = true;
        Close();
    }

    // ---------------------------------------------------------------- where the window was
    void KeepPlace()
    {
        var r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        try { File.WriteAllText(WindowFile, string.Join(" ", r.X, r.Y, r.Width, r.Height, WindowState == FormWindowState.Maximized ? 1 : 0)); } catch (Exception) { }
    }

    void RestorePlace()
    {
        try
        {
            var v = File.ReadAllText(WindowFile).Split(' ').Select(int.Parse).ToArray();
            var r = new Rectangle(v[0], v[1], v[2], v[3]);
            if (!Screen.AllScreens.Any(s => s.WorkingArea.IntersectsWith(Rectangle.Inflate(r, -80, -80)))) return;
            StartPosition = FormStartPosition.Manual; Bounds = r;
            if (v[4] == 1) WindowState = FormWindowState.Maximized;
        }
        catch (Exception) { }
    }

    // ---------------------------------------------------------------- for testing: PDFLIB_SCRIPT is run in the page; its answer and a picture go to PDFLIB_OUT
    async void Test()
    {
        var script = Environment.GetEnvironmentVariable("PDFLIB_SCRIPT"); var outTo = Environment.GetEnvironmentVariable("PDFLIB_OUT");
        if (script == null || outTo == null || tested) return;
        tested = true;
        var js = "window.__done = null; (async () => {" + File.ReadAllText(script, Encoding.UTF8) + "})().then((v) => (window.__done = JSON.stringify(v)), (e) => (window.__done = JSON.stringify({ failed: String(e) + ' ' + (e.stack || '') }))); null";
        await web.CoreWebView2.ExecuteScriptAsync(js);
        for (int i = 0; i < 1200; i++)
        {
            var v = json.Deserialize<string>(await web.CoreWebView2.ExecuteScriptAsync("window.__done"));
            var shot = json.Deserialize<string>(await web.CoreWebView2.ExecuteScriptAsync("window.__shot || null"));
            if (shot != null)
            {
                using (var f = File.Create(Path.Combine(outTo, shot + ".png"))) await web.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, f);
                await web.CoreWebView2.ExecuteScriptAsync("window.__shot = null");
            }
            if (v != null) { File.WriteAllText(Path.Combine(outTo, "answer.json"), v, new UTF8Encoding(false)); break; }
            await Task.Delay(100);
        }
        Close();
    }
    bool tested;
}

// The programs that were started end with this one, whatever happens to it.
sealed class Job : IDisposable
{
    [StructLayout(LayoutKind.Sequential)] struct Basic { public long a, b; public uint Flags; public UIntPtr c, d; public uint e; public UIntPtr f; public uint g, h; }
    [StructLayout(LayoutKind.Sequential)] struct Io { public ulong a, b, c, d, e, f; }
    [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic Basic; public Io Io; public UIntPtr a, b, c, d; }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr a, string n);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr j, int kind, ref Extended i, uint size);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    IntPtr handle = CreateJobObject(IntPtr.Zero, null);
    public Job() { var i = new Extended(); i.Basic.Flags = 0x2000; SetInformationJobObject(handle, 9, ref i, (uint)Marshal.SizeOf(i)); }
    public void Add(Process p) { AssignProcessToJobObject(handle, p.Handle); }
    public void Dispose() { if (handle != IntPtr.Zero) CloseHandle(handle); handle = IntPtr.Zero; }
}

// Windows' own dialog for choosing a folder.
static class FolderDialog
{
    [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class Dialog { }
    [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileDialog
    {
        [PreserveSig] int Show(IntPtr owner);
        void SetFileTypes(); void SetFileTypeIndex(); void GetFileTypeIndex(); void Advise(); void Unadvise();
        void SetOptions(uint o); void GetOptions(out uint o);
        void SetDefaultFolder(IShellItem i); void SetFolder(IShellItem i); void GetFolder(); void GetCurrentSelection();
        void SetFileName(); void GetFileName();
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string t); void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string t); void SetFileNameLabel();
        void GetResult(out IShellItem i);
    }
    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem { void BindToHandler(); void GetParent(); void GetDisplayName(uint kind, [MarshalAs(UnmanagedType.LPWStr)] out string name); void GetAttributes(); void Compare(); }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)] static extern void SHCreateItemFromParsingName(string path, IntPtr c, [MarshalAs(UnmanagedType.LPStruct)] Guid id, out IShellItem i);

    public static string Ask(IntPtr owner, string title, string start)
    {
        var d = (IFileDialog)new Dialog();
        try
        {
            d.GetOptions(out uint o); d.SetOptions(o | 0x20 | 0x40);      // a folder, on this computer
            d.SetTitle(title); d.SetOkButtonLabel("Use this folder");
            try { SHCreateItemFromParsingName(start, IntPtr.Zero, typeof(IShellItem).GUID, out IShellItem s); d.SetDefaultFolder(s); } catch (Exception) { }
            if (d.Show(owner) != 0) return null;
            d.GetResult(out IShellItem r); r.GetDisplayName(0x80058000, out string path);
            return path;
        }
        finally { Marshal.ReleaseComObject(d); }
    }
}

// Reads the words on scanned pages with the text recognition of Windows. Works offline; the PDF is only read.
static class Reader
{
    public static int Run(string[] args)
    {
        try { return Task.Run(() => Read(args)).GetAwaiter().GetResult(); }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
    }

    static async Task<int> Read(string[] args)
    {
        var o = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" };
        var engine = Windows.Media.Ocr.OcrEngine.TryCreateFromUserProfileLanguages()
            ?? Windows.Media.Ocr.OcrEngine.AvailableRecognizerLanguages.Select(l => Windows.Media.Ocr.OcrEngine.TryCreateFromLanguage(l)).FirstOrDefault(e => e != null);
        if (engine == null) { Console.Error.WriteLine("Windows has no language for text recognition"); return 2; }
        var file = await Windows.Storage.StorageFile.GetFileFromPathAsync(Path.GetFullPath(args[1]));
        var pdf = await Windows.Data.Pdf.PdfDocument.LoadFromFileAsync(file);
        var json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
        foreach (var word in args.Skip(2))
        {
            if (!uint.TryParse(word, out uint n) || n < 1 || n > pdf.PageCount) continue;
            var lines = new List<object[]>();
            try
            {
                using (var page = pdf.GetPage(n - 1)) using (var s = new Windows.Storage.Streams.InMemoryRandomAccessStream())
                {
                    double k = Math.Min(2200, Windows.Media.Ocr.OcrEngine.MaxImageDimension) / Math.Max(page.Size.Width, page.Size.Height);
                    await page.RenderToStreamAsync(s, new Windows.Data.Pdf.PdfPageRenderOptions { DestinationWidth = (uint)(page.Size.Width * k), DestinationHeight = (uint)(page.Size.Height * k) });
                    var picture = await Windows.Graphics.Imaging.BitmapDecoder.CreateAsync(s);
                    using (var b = await picture.GetSoftwareBitmapAsync(Windows.Graphics.Imaging.BitmapPixelFormat.Bgra8, Windows.Graphics.Imaging.BitmapAlphaMode.Premultiplied))
                    {
                        double w = b.PixelWidth, h = b.PixelHeight;
                        foreach (var l in (await engine.RecognizeAsync(b)).Lines)
                        {
                            double x0 = l.Words.Min(q => q.BoundingRect.X), y0 = l.Words.Min(q => q.BoundingRect.Y), x1 = l.Words.Max(q => q.BoundingRect.Right), y1 = l.Words.Max(q => q.BoundingRect.Bottom);
                            lines.Add(new object[] { l.Text, Math.Round(x0 / w, 4), Math.Round(y0 / h, 4), Math.Round((x1 - x0) / w, 4), Math.Round((y1 - y0) / h, 4) });
                        }
                    }
                }
            }
            catch (Exception e) { Console.Error.WriteLine("page " + n + ": " + e.Message); }
            o.WriteLine(json.Serialize(new Dictionary<string, object> { { "n", n }, { "lines", lines } }));
        }
        return 0;
    }
}
