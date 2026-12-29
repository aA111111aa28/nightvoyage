using System;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace NightVoyage
{
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            if (args.Length < 1)
            {
                MessageBox.Show("用法：NightVoyageWindow.exe <url> [title] [data-dir] [icon]");
                return 2;
            }
            string url = args[0];
            string title = args.Length > 1 ? args[1] : "夜航 · 世界书";
            string dataDir = args.Length > 2 ? args[2] : Path.Combine(Path.GetDirectoryName(Application.ExecutablePath), "webview");
            string icon = args.Length > 3 ? args[3] : "";
            MainForm form = new MainForm(url, title, dataDir, icon);
            Application.Run(form);
            return form.ExitCode;
        }
    }

    public class MainForm : Form
    {
        private readonly WebView2 webView = new WebView2();
        private readonly string url;
        private readonly string dataDir;
        private bool failedShown = false;
        public int ExitCode = 0;

        public MainForm(string url, string title, string dataDir, string iconPath)
        {
            this.url = url;
            this.dataDir = dataDir;
            this.Text = title;
            this.Width = 1440;
            this.Height = 920;
            this.MinimumSize = new Size(1000, 640);
            this.StartPosition = FormStartPosition.CenterScreen;
            this.BackColor = Color.FromArgb(247, 241, 228);
            try
            {
                if (!String.IsNullOrEmpty(iconPath) && File.Exists(iconPath))
                    this.Icon = new Icon(iconPath);
            }
            catch { }
            webView.Dock = DockStyle.Fill;
            webView.DefaultBackgroundColor = Color.FromArgb(247, 241, 228);
            this.Controls.Add(webView);
            this.Shown += this.OnShown;
        }

        private async void OnShown(object sender, EventArgs e)
        {
            try
            {
                Directory.CreateDirectory(dataDir);
                CoreWebView2EnvironmentOptions options = new CoreWebView2EnvironmentOptions();
                string debugPort = Environment.GetEnvironmentVariable("NV_WEBVIEW_DEBUG_PORT");
                if (!String.IsNullOrEmpty(debugPort))
                    options.AdditionalBrowserArguments = "--remote-debugging-port=" + debugPort;
                CoreWebView2Environment env = await CoreWebView2Environment.CreateAsync(null, dataDir, options);
                await webView.EnsureCoreWebView2Async(env);
                if (webView.CoreWebView2 != null)
                {
                    webView.CoreWebView2.Settings.IsStatusBarEnabled = false;
                    webView.CoreWebView2.Settings.IsZoomControlEnabled = true;
                    webView.CoreWebView2.Settings.AreDevToolsEnabled = false;
                    webView.CoreWebView2.Navigate(url);
                }
            }
            catch (Exception ex)
            {
                if (!failedShown)
                {
                    failedShown = true;
                    ExitCode = 3;
                    MessageBox.Show(this, "原生窗口启动失败：" + ex.Message + "\n\n请确认已安装 Microsoft Edge WebView2 Runtime。", this.Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
                    this.Close();
                }
            }
        }
    }
}
