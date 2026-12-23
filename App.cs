using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;

[assembly:System.Reflection.AssemblyTitle("ZimPLAY")]
[assembly:System.Reflection.AssemblyProduct("ZimPLAY")]
[assembly:System.Reflection.AssemblyFileVersion("1.3.6.0")]
[assembly:System.Reflection.AssemblyVersion("1.3.6.0")]

sealed class MainForm : Form
{
    readonly TextBox url = new TextBox(), sourceFolder = new TextBox(), destination = new TextBox(), log = new TextBox();
    readonly Button browse = new Button(), browseSource = new Button(), install = new Button(), run = new Button(), cancel = new Button(), open = new Button();
    readonly Label status = new Label();
    readonly ProgressBar progress = new ProgressBar();
    readonly CheckBox deno = new CheckBox(), comparePreview = new CheckBox();
    readonly ComboBox mode = new ComboBox(), device = new ComboBox();
    readonly Label modeHelp = new Label(), sourceLabel = new Label();
    readonly ColumnStyle sourceBrowseColumn = new ColumnStyle(SizeType.Absolute,0);
    readonly string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    readonly string app = AppDomain.CurrentDomain.BaseDirectory;
    string Venv { get { return Path.Combine(local, "SiteParaZIM", "runtime-v1"); } }
    string EnvPython { get { return Path.Combine(Venv, "Scripts", "python.exe"); } }
    string Winget { get { return Path.Combine(local, "Microsoft", "WindowsApps", "winget.exe"); } }
    string Deno { get { return Path.Combine(local, "Microsoft", "WinGet", "Links", "deno.exe"); } }
    string Settings { get { return Path.Combine(local, "SiteParaZIMPreview", "destino.txt"); } }
    bool busy, completed, partial;
    CancellationTokenSource generation;
    string output, lastOutputDirectory;
    static readonly string[] packages = {"libzim==4.1.0","beautifulsoup4==4.15.0","openpyxl==3.1.5","defusedxml==0.7.1","imageio-ffmpeg==0.8.2","yt-dlp[default]==2026.12.12"};
    const string BrowserPackage = "playwright==1.66.1";
    const string BrowserImport = "from playwright.sync_api import sync_playwright";
    const string Imports = "import libzim, bs4, openpyxl, yt_dlp, defusedxml, imageio_ffmpeg; assert openpyxl.DEFUSEDXML";
    const string PythonCheck = "import sys; assert (3,11)<=sys.version_info[:2]<=(3,15) and sys.maxsize>2**32; import venv,ensurepip";
    public MainForm()
    {
        Text="ZimPLAY 1.3.6"; Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath); Font=new Font("Segoe UI",10); ClientSize=new Size(750, 620);
        MinimumSize=new Size(700, 550); StartPosition=FormStartPosition.CenterScreen; BackColor=Color.FromArgb(245,248,247);
        AutoScaleMode=AutoScaleMode.Font;
        var container=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(22),ColumnCount=1,RowCount=13};
        container.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        foreach(int h in new[]{47,22,42,26,42,38,36,29,46,26,30,24}) container.RowStyles.Add(new RowStyle(SizeType.Absolute,h));
        container.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        var title=new Label{Text="ZimPLAY",Font=new Font("Segoe UI",22,FontStyle.Bold),Dock=DockStyle.Fill,ForeColor=Color.FromArgb(18,65,56)};
        container.Controls.Add(title,0,0);
        sourceLabel.Text="Link do site público";sourceLabel.Dock=DockStyle.Fill;
        container.Controls.Add(sourceLabel,0,1);
        var source=new TableLayoutPanel{ColumnCount=2,RowCount=1,Dock=DockStyle.Fill};
        source.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));source.ColumnStyles.Add(sourceBrowseColumn);
        source.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        var sourceInput=new Panel{Dock=DockStyle.Fill};
        url.Dock=DockStyle.Fill;url.AccessibleName="Link do site público";sourceInput.Controls.Add(url);
        sourceFolder.Dock=DockStyle.Fill;sourceFolder.Visible=false;sourceFolder.AccessibleName="Pasta local de origem";sourceInput.Controls.Add(sourceFolder);
        source.Controls.Add(sourceInput,0,0);
        browseSource.Dock=DockStyle.None;browseSource.Anchor=AnchorStyles.Left|AnchorStyles.Right;browseSource.Height=28;browseSource.Text="Escolher…";browseSource.Visible=false;browseSource.AccessibleName="Escolher a pasta de origem";
        source.Controls.Add(browseSource,1,0);
        container.Controls.Add(source,0,2);
        container.Controls.Add(new Label{Text="Local do arquivo .zim",Dock=DockStyle.Fill,TextAlign=ContentAlignment.BottomLeft},0,3);
        var path=new TableLayoutPanel{ColumnCount=2,RowCount=1,Dock=DockStyle.Fill};
        path.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        path.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));path.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,110));
        destination.Dock=DockStyle.Fill; path.Controls.Add(destination,0,0);
        browse.Text="Escolher…"; browse.Dock=DockStyle.Fill;path.Controls.Add(browse,1,0);
        container.Controls.Add(path,0,4);
        var modes=new TableLayoutPanel{ColumnCount=3,Dock=DockStyle.Fill};
        modes.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,60));
        modes.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,239));
        modes.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        modes.Controls.Add(new Label{Text="Modo",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft},0,0);
        mode.Items.AddRange(new object[]{"Leve","Fiel ao original (experimental)","Pasta local"});
        mode.DropDownStyle=ComboBoxStyle.DropDownList;mode.Dock=DockStyle.Fill;mode.SelectedIndex=0;mode.AccessibleName="Modo de geração";
        modes.Controls.Add(mode,1,0);
        comparePreview.Text="Gerar prévia comparativa";comparePreview.Dock=DockStyle.Fill;comparePreview.Enabled=false;
        modes.Controls.Add(comparePreview,2,0);
        modeHelp.Text="Leve: mantém o layout simplificado atual.";modeHelp.Dock=DockStyle.Fill;modeHelp.AutoEllipsis=true;
        mode.SelectedIndexChanged+=(a,b)=>{SetModeHelp();SetStatus(mode.SelectedIndex==2?"Escolha a pasta de origem e a pasta de destino.":"Escolha uma pasta e informe o link.");};
        container.Controls.Add(modes,0,5);
        var devices=new TableLayoutPanel{ColumnCount=3,Dock=DockStyle.Fill};
        devices.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,60));
        devices.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,239));
        devices.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        devices.Controls.Add(new Label{Text="Gerar",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft},0,0);
        device.Items.AddRange(new object[]{"PC (original)","Celular (adaptado)","PC + Celular"});
        device.DropDownStyle=ComboBoxStyle.DropDownList;device.Dock=DockStyle.Fill;device.SelectedIndex=0;device.AccessibleName="Gerar para PC ou celular";device.Enabled=false;
        devices.Controls.Add(device,1,0);
        devices.Controls.Add(new Label{Text="Leve e Pasta local: ambos os dispositivos",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft,AutoEllipsis=true},2,0);
        container.Controls.Add(devices,0,6);container.Controls.Add(modeHelp,0,7);
        var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false,Padding=new Padding(0,4,0,0)};
        ButtonStyle(install,"Instalar dependências",171); ButtonStyle(run,"Gerar arquivo .zim",153); ButtonStyle(open,"Abrir local",106); ButtonStyle(cancel,"Cancelar",101); cancel.Enabled=false;
        run.BackColor=Color.FromArgb(24,95,77);run.ForeColor=Color.White;run.FlatAppearance.BorderSize=0;
        actions.Controls.Add(install);actions.Controls.Add(run);actions.Controls.Add(cancel);actions.Controls.Add(open);container.Controls.Add(actions,0,8);
        deno.Text="Incluir Deno (recomendado para vídeos do YouTube)";deno.Checked=true;deno.Dock=DockStyle.Fill;
        container.Controls.Add(deno,0,9);
        progress.Dock=DockStyle.Fill;progress.Margin=new Padding(4,6,4,6);container.Controls.Add(progress,0,10);
        status.Text="Escolha uma pasta e informe o link.";status.Dock=DockStyle.Fill;status.AutoEllipsis=true;container.Controls.Add(status,0,11);
        log.Multiline=true;log.ReadOnly=true;log.WordWrap=true;log.ScrollBars=ScrollBars.Vertical;log.Dock=DockStyle.Fill;
        log.BackColor=Color.White;container.Controls.Add(log,0,12);Controls.Add(container);
        try { if(File.Exists(Settings)) destination.Text=File.ReadAllText(Settings,Encoding.UTF8).Trim(); } catch(IOException){}
        if(String.IsNullOrWhiteSpace(destination.Text)) destination.Text=Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        destination.TextChanged+=(a,b)=>lastOutputDirectory=null;
        browse.Click+=(a,b)=>Choose(destination,"Escolha onde salvar os arquivos .zim");
        browseSource.Click+=(a,b)=>Choose(sourceFolder,"Escolha a pasta de origem com textos, fotos e vídeos");
        open.Click+=(a,b)=>OpenOutputLocation();
        install.Click+=async(a,b)=>await Start(true);
        run.Click+=async(a,b)=>await Start(false);
        cancel.Click+=(a,b)=>RequestCancel();
        FormClosing+=(a,b)=> {
            if(!busy)return;
            b.Cancel=true;
            if(generation!=null){
                if(!generation.IsCancellationRequested && MessageBox.Show(this,"Cancelar a geração em andamento?","ZimPLAY",MessageBoxButtons.YesNo,MessageBoxIcon.Question)==DialogResult.Yes)RequestCancel();
            }else MessageBox.Show(this,"Aguarde a instalação em andamento terminar antes de fechar.","ZimPLAY");
        };
        Append("Use somente conteúdo público que você tenha autorização para arquivar. O arquivo final abre no Kiwix.");
    }
    static void ButtonStyle(Button b,string label,int width){b.Text=label;b.Width=width;b.Height=33;b.FlatStyle=FlatStyle.Flat;b.Margin=new Padding(3,2,8,1);}
    void OpenOutputLocation()
    {
        try {
            string chosen=lastOutputDirectory??destination.Text.Trim();
            if(String.IsNullOrWhiteSpace(chosen) || !Directory.Exists(chosen)){
                SetStatus("A pasta de saída não está disponível: "+chosen);
                return;
            }
            // Let Windows open the directory itself: explorer's command line can
            // otherwise fall back to its default location for quoted drive roots.
            Process.Start(new ProcessStartInfo(Path.GetFullPath(chosen)){UseShellExecute=true,Verb="open"});
        }catch(Exception e){SetStatus("Não foi possível abrir a pasta de saída: "+e.Message);}
    }
    void Choose(TextBox box,string description)
    {
        using(var d=new FolderBrowserDialog()){d.Description=description; if(Directory.Exists(box.Text))d.SelectedPath=box.Text;if(d.ShowDialog(this)==DialogResult.OK)box.Text=d.SelectedPath;}
    }
    protected override void OnShown(EventArgs e){base.OnShown(e);url.Focus();}
    void Ui(Action action){ if(IsDisposed || !IsHandleCreated)return; if(InvokeRequired) BeginInvoke(action); else action(); }
    void Append(string line){ if(log.TextLength>53000)log.Text=log.Text.Substring(Math.Max(0,log.TextLength-30000));log.AppendText(line+Environment.NewLine); }
    void SetStatus(string s){status.Text=s;}
    void ShowProgress(string s,int done=0,int total=0)
    {
        SetStatus(s);
        if(total<=0){progress.Style=ProgressBarStyle.Marquee;progress.MarqueeAnimationSpeed=27;}
        else{progress.Style=ProgressBarStyle.Continuous;progress.Value=Math.Min(100,Math.Max(0,(int)((long)done*100/total)));}
    }
    void SetModeHelp(){
        bool faithful=mode.SelectedIndex==1, folder=mode.SelectedIndex==2;
        comparePreview.Enabled=faithful&&!busy;device.Enabled=faithful&&!busy;
        deno.Enabled=!folder&&!busy;
        sourceLabel.Text=folder?"Pasta local de origem":"Link do site público";
        sourceBrowseColumn.Width=folder?110:0;
        sourceFolder.Visible=browseSource.Visible=folder;
        url.Visible=!folder;
        modeHelp.Text=folder?"Pasta local: os vídeos mantêm a resolução de origem.":faithful?"Fiel: requer Chrome ou Edge já instalado; instale as dependências deste modo.":"Leve: mantém o layout simplificado atual.";
    }
    void Busy(bool b){busy=b;browseSource.Enabled=browse.Enabled=install.Enabled=run.Enabled=open.Enabled=deno.Enabled=mode.Enabled=!b;sourceFolder.ReadOnly=url.ReadOnly=destination.ReadOnly=b;cancel.Enabled=b && generation!=null && !generation.IsCancellationRequested;SetModeHelp();}
    void RequestCancel(){
        if(generation==null || generation.IsCancellationRequested)return;
        cancel.Enabled=false;
        generation.Cancel();
        ShowProgress("Cancelando a geração…");
    }
    static string Arg(string s)
    {
        var b=new StringBuilder("\""); int slash=0;
        foreach(char c in s){if(c=='\\'){slash++;continue;} if(c=='"'){b.Append('\\',slash*2+1);}else{b.Append('\\',slash);}b.Append(c);slash=0;}
        b.Append('\\',slash*2);return b.Append('"').ToString();
    }
    // A job ends Python and all its descendants together (including browser and FFmpeg).
    // The helper cannot start them until it has been assigned to that job.
    const string JobWorker="--internal-zim-job";
    const int JobObjectExtendedLimitInformation=9;
    const uint JobKillOnClose=0x00002000;
    [StructLayout(LayoutKind.Sequential)]
    struct BasicJobLimits {
        public long ProcessTime, JobTime;
        public uint Flags;
        public UIntPtr MinWorkingSet, MaxWorkingSet;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint Priority, SchedulingClass;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct JobIoCounters {
        public ulong ReadOperations, WriteOperations, OtherOperations, ReadBytes, WriteBytes, OtherBytes;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct ExtendedJobLimits {
        public BasicJobLimits Basic;
        public JobIoCounters Io;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern SafeFileHandle CreateJobObject(IntPtr attributes,string name);
    [DllImport("kernel32.dll", SetLastError=true)]
    [return:MarshalAs(UnmanagedType.Bool)]
    static extern bool SetInformationJobObject(SafeFileHandle job,int infoClass,ref ExtendedJobLimits info,uint length);
    [DllImport("kernel32.dll", SetLastError=true)]
    [return:MarshalAs(UnmanagedType.Bool)]
    static extern bool AssignProcessToJobObject(SafeFileHandle job,IntPtr process);
    static SafeFileHandle NewJob(){
        var job=CreateJobObject(IntPtr.Zero,null);
        if(job.IsInvalid){int error=Marshal.GetLastWin32Error();job.Dispose();throw new Win32Exception(error,"Não foi possível criar o controle de cancelamento do Windows.");}
        var info=new ExtendedJobLimits();
        info.Basic.Flags=JobKillOnClose;
        if(!SetInformationJobObject(job,JobObjectExtendedLimitInformation,ref info,(uint)Marshal.SizeOf(typeof(ExtendedJobLimits)))){
            int error=Marshal.GetLastWin32Error();job.Dispose();throw new Win32Exception(error,"Não foi possível configurar o controle de cancelamento do Windows.");
        }
        return job;
    }
    static int WorkerMain(string[] args){
        if(args.Length!=3 || Console.ReadLine()!="RUN")return 2;
        try{
            string expected=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SiteParaZIM","runtime-v1","Scripts","python.exe");
            if(!String.Equals(Path.GetFullPath(args[1]),expected,StringComparison.OrdinalIgnoreCase))return 2;
            var si=new ProcessStartInfo(args[1],args[2]){UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true};
            using(var child=Process.Start(si)){
                // No third-party programs may ask for input in this worker.
                child.StandardInput.Close();
                var forward=child.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput());
                var forwardError=child.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError());
                child.WaitForExit();
                Task.WaitAll(forward,forwardError);
                return child.ExitCode;
            }
        }catch(Exception e){Console.Error.WriteLine(e.Message);return 1;}
    }
    int ProcessRun(string exe,IEnumerable<string> args,Action<string> receive=null,string token=null,int timeout=0,CancellationToken cancellation=default(CancellationToken))
    {
        cancellation.ThrowIfCancellationRequested();
        string command=String.Join(" ",args.Select(Arg));
        bool controlled=cancellation.CanBeCanceled;
        var si=new ProcessStartInfo(controlled?typeof(MainForm).Assembly.Location:exe,
            controlled?String.Join(" ",new[]{JobWorker,exe,command}.Select(Arg)):command)
            {UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=controlled,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8,WorkingDirectory=app};
        si.EnvironmentVariables["PYTHONUTF8"]="1";
        si.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        if(File.Exists(Deno))si.EnvironmentVariables["PATH"]=Path.GetDirectoryName(Deno)+";"+si.EnvironmentVariables["PATH"];
        if(token!=null)si.EnvironmentVariables["ZIM_PROGRESS_TOKEN"]=token;
        using(var p=new Process{StartInfo=si}){
            p.OutputDataReceived+=(o,e)=>{if(e.Data!=null && receive!=null)receive(e.Data);};
            p.ErrorDataReceived+=(o,e)=>{if(e.Data!=null && receive!=null)receive(e.Data);};
            if(controlled){
                using(var job=NewJob()){
                    p.Start();
                    if(!AssignProcessToJobObject(job,p.Handle)){
                        int error=Marshal.GetLastWin32Error();
                        // No gate was sent. Closing stdin makes the idle helper exit.
                        p.StandardInput.Close();
                        if(!p.WaitForExit(1000)){try{p.Kill();}catch(InvalidOperationException){}}
                        throw new Win32Exception(error,"O Windows não permitiu proteger a geração com cancelamento.");
                    }
                    p.BeginOutputReadLine();p.BeginErrorReadLine();
                    cancellation.ThrowIfCancellationRequested();
                    p.StandardInput.WriteLine("RUN");p.StandardInput.Close();
                    var elapsed=Stopwatch.StartNew();
                    while(!p.WaitForExit(80)){
                        if(cancellation.IsCancellationRequested || (timeout>0 && elapsed.ElapsedMilliseconds>=timeout)){
                            job.Dispose();
                            // Bounded wait even if Windows cannot signal the pipe EOF promptly.
                            p.WaitForExit(1500);
                            cancellation.ThrowIfCancellationRequested();
                            return -1;
                        }
                    }
                    p.WaitForExit();
                    if(p.ExitCode!=0)cancellation.ThrowIfCancellationRequested();
                    return p.ExitCode;
                }
            }
            p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
            if(timeout>0 && !p.WaitForExit(timeout)){try{p.Kill();}catch(InvalidOperationException){} return -1;}
            p.WaitForExit();return p.ExitCode;
        }
    }
    bool TryProbe(string p,string code,string first=null,CancellationToken cancellation=default(CancellationToken))
    {
        try{return File.Exists(p) && ProcessRun(p,(first==null?new string[0]:new[]{first}).Concat(new[]{"-I","-c",code}),timeout:18000,cancellation:cancellation)==0;}
        catch(OperationCanceledException){throw;}
        catch(Win32Exception){if(cancellation.CanBeCanceled)throw;return false;}
        catch(Exception){return false;}
    }
    IEnumerable<string> PythonCandidates()
    {
        foreach(var root in new[]{Registry.CurrentUser,Registry.LocalMachine})
            using(var key=root.OpenSubKey(@"Software\Python\PythonCore"))
                if(key!=null)foreach(var ver in key.GetSubKeyNames().OrderByDescending(x=>x))
                using(var sub=key.OpenSubKey(ver+@"\InstallPath"))
                    if(sub!=null){string x=sub.GetValue("ExecutablePath") as string; string y=sub.GetValue("") as string;
                        if(!String.IsNullOrEmpty(x) && Path.IsPathRooted(x))yield return x; else if(!String.IsNullOrEmpty(y) && Path.IsPathRooted(y))yield return Path.Combine(y,"python.exe"); }
        for(int i=15;i>=11;i--) yield return Path.Combine(local,"Programs","Python","Python3"+i,"python.exe");
    }
    void Line(string s){Ui(()=>Append(s));}
    void Stage(string s){Ui(()=>ShowProgress(s));}
    void WingetInstall(string id)
    {
        if(!File.Exists(Winget))throw new InvalidOperationException("O Windows não encontrou o winget. Instale o App Installer oficial ou instale Python 3.13 (64 bits) e Deno pelos sites oficiais e tente novamente.");
        int result=ProcessRun(Winget,new[]{"install","--id",id,"--exact","--source","winget","--scope","user","--silent","--accept-source-agreements","--accept-package-agreements","--disable-interactivity"},Line);
        if(result!=0)throw new InvalidOperationException("O winget não concluiu a instalação de "+id+". Veja os detalhes abaixo. Código: "+result+".");
    }
    void InstallDeps(bool includeDeno,bool faithful)
    {
        Stage("Verificando Python e ambiente local…");
        bool hasRuntime=TryProbe(EnvPython,PythonCheck);
        if(!hasRuntime){
            string python=PythonCandidates().FirstOrDefault(p=>TryProbe(p,PythonCheck));
            if(python==null){Stage("Instalando Python 3.13 de 64 bits…");WingetInstall("Python.Python.3.13");python=PythonCandidates().FirstOrDefault(p=>TryProbe(p,PythonCheck));}
            if(python==null)throw new InvalidOperationException("Python compatível não localizado após a instalação.");
            Stage("Criando ambiente isolado…");
            if(ProcessRun(python,new[]{"-I","-m","venv",Venv},Line)!=0)throw new InvalidOperationException("Não foi possível criar o ambiente Python.");
        }
        Stage("Baixando e instalando componentes do ZIM e vídeo…");
        if(!TryProbe(EnvPython,Imports) && ProcessRun(EnvPython,new[]{"-I","-m","pip","--isolated","install","--disable-pip-version-check","--no-input","--only-binary=:all:","--index-url","https://pypi.org/simple"}.Concat(packages),Line)!=0)
            throw new InvalidOperationException("A instalação dos componentes não foi concluída.");
        Stage("Verificando componentes instalados…");
        if(!TryProbe(EnvPython,Imports))throw new InvalidOperationException("Os componentes foram baixados, mas não passaram na verificação.");
        if(faithful && !TryProbe(EnvPython,BrowserImport)){
            Stage("Instalando o conector do navegador para o modo Fiel…");
            if(ProcessRun(EnvPython,new[]{"-I","-m","pip","--isolated","install","--disable-pip-version-check","--no-input","--only-binary=:all:","--index-url","https://pypi.org/simple",BrowserPackage},Line)!=0 || !TryProbe(EnvPython,BrowserImport))
                throw new InvalidOperationException("Não foi possível instalar o conector do navegador. O modo Leve não depende dele.");
        }
        if(includeDeno && !File.Exists(Deno) && !HasDenoOnPath()) {
            Stage("Instalando Deno para vídeos do YouTube…");
            WingetInstall("DenoLand.Deno");
            if(!File.Exists(Deno) && !HasDenoOnPath()) Line("Deno instalado pelo winget, mas não localizado nesta sessão. Feche e reabra o app se necessário.");
        }
    }
    bool HasDenoOnPath(){
        foreach(string dir in (Environment.GetEnvironmentVariable("PATH")??"").Split(';')){
            try{if(Path.IsPathRooted(dir) && File.Exists(Path.Combine(dir,"deno.exe")))return true;}
            catch(ArgumentException){}
        }return false;
    }
    void Engine(string address,string origin,string path,bool faithful,bool preview,bool mobile,bool both,CancellationToken cancellation)
    {
        Stage("Verificando dependências…");
        if(!TryProbe(EnvPython,Imports,cancellation:cancellation))throw new InvalidOperationException("Clique em Instalar dependências antes de gerar.");
        var token="__ZIM_"+Guid.NewGuid().ToString("N")+"__";
        var results=new List<string>();bool isPartial=false;
        if(faithful && !TryProbe(EnvPython,BrowserImport,cancellation:cancellation))
            throw new InvalidOperationException("Selecione Fiel ao original e clique em Instalar dependências antes de gerar neste modo.");
        var args=new List<string>{"-I","-u",Path.Combine(app,"motor.py"),"--dest",path};
        if(origin!=null){args.Add("--source-folder");args.Add(origin);}
        else{args.Add("--url");args.Add(address);}
        if(faithful)args.Add("--faithful");
        if(faithful && mobile)args.Add("--mobile");
        if(faithful && both)args.Add("--both");
        if(faithful && preview)args.Add("--compare-preview");
        int code=ProcessRun(EnvPython,args,line=>{
            if(!line.StartsWith(token,StringComparison.Ordinal)){Line(line);return;}
            try {
                var d=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(line.Substring(token.Length));
                string stage=(string)d["stage"],detail=(string)d["detail"];int done=(int)d["done"],total=(int)d["total"];
                string label=stage=="site"?"Leitura do site":stage=="recursos"?"Download de recursos":stage=="media"?"Download e conversão":stage=="montagem"?"Montagem do ZIM":"Verificação";
                if(stage=="concluido"||stage=="parcial"){
                    string result=Path.GetFullPath(detail);
                    if(File.Exists(result) && String.Equals(CanonicalDir(Path.GetDirectoryName(result)),CanonicalDir(path),StringComparison.OrdinalIgnoreCase) && !results.Contains(result,StringComparer.OrdinalIgnoreCase)){
                        results.Add(result);isPartial|=stage=="parcial";
                        Line("Arquivo verificado: "+result);
                    }
                }
                else Ui(()=>{if(!cancellation.IsCancellationRequested)ShowProgress(label+"  |  "+detail,done,total);});
            }catch(Exception){Line("Aviso: indicador de etapa não pôde ser lido.");}
        },token,cancellation:cancellation);
        if(code!=0)throw new InvalidOperationException("A geração não terminou. Veja os detalhes no histórico e na pasta de diagnóstico indicada.");
        if(results.Count!=(both?2:1) || results.Any(r=>!File.Exists(r)))
        {
            cancellation.ThrowIfCancellationRequested();
            throw new InvalidOperationException("Não foi possível confirmar o arquivo na pasta escolhida. Confira o histórico.");
        }
        output=String.Join(Environment.NewLine,results);lastOutputDirectory=Path.GetDirectoryName(results[0]);partial=isPartial;completed=true;
    }
    static string CanonicalDir(string path){return Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar,Path.AltDirectorySeparatorChar);}
    async Task Start(bool setup)
    {
        if(busy)return;
        string path=destination.Text.Trim(),address=url.Text.Trim(),origin=null;
        bool folder=mode.SelectedIndex==2,includeDeno=deno.Checked && !folder,faithful=mode.SelectedIndex==1,preview=comparePreview.Checked,mobile=faithful && device.SelectedIndex==1,both=faithful && device.SelectedIndex==2;
        if(!setup){
            if(!Directory.Exists(path)){SetStatus("Escolha uma pasta de destino existente.");return;}
            if(folder){
                origin=sourceFolder.Text.Trim();
                if(!Directory.Exists(origin)){SetStatus("Escolha uma pasta de origem existente.");return;}
                origin=Path.GetFullPath(origin);
            }else{
                if(address.Length>4096){SetStatus("O endereço está longo demais.");return;}
                if(!address.Contains("://"))address="https://"+address;
                Uri u;
                if(!Uri.TryCreate(address,UriKind.Absolute,out u) || (u.Scheme!="http"&&u.Scheme!="https") || u.Host.Length==0 || u.UserInfo.Length!=0){SetStatus("Informe um link HTTP ou HTTPS sem usuário ou senha.");return;}
                address=u.AbsoluteUri;
            }
            path=Path.GetFullPath(path);
        }
        string setupPrompt="Instalar os componentes no seu perfil de usuário? A primeira vez precisa de internet.";
        if(faithful)setupPrompt+="\n\nO modo Fiel também baixa o conector do navegador; não instala Chrome ou Edge.";
        if(setup && MessageBox.Show(this,setupPrompt,"Dependências",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        log.Clear(); completed=false;partial=false;output=null;
        generation=setup?null:new CancellationTokenSource();
        Busy(true);
        try {
            if(setup)await Task.Run(()=>InstallDeps(includeDeno,faithful));
            else {
                try{Directory.CreateDirectory(Path.GetDirectoryName(Settings));File.WriteAllText(Settings,path,Encoding.UTF8);}catch(IOException){}
                var cancellation=generation.Token;
                await Task.Run(()=>Engine(address,origin,path,faithful,preview,mobile,both,cancellation));
            }
            if(setup){
                bool denoPending=includeDeno&&!File.Exists(Deno)&&!HasDenoOnPath();
                string message=denoPending?"As dependências do ZIM estão prontas, mas o Deno ainda não foi localizado. Reabra o programa antes de testar vídeos do YouTube.":"Dependências verificadas. Você já pode gerar o ZIM.";
                ShowProgress(message,1,1);
                Outcome(message,denoPending?MessageBoxIcon.Warning:MessageBoxIcon.Information);
            }else if(completed){
                string result=partial?"Há ZIM parcial. Confira os relatórios.":both?"Dois arquivos ZIM gerados e verificados.":"ZIM gerado e verificado.";
                ShowProgress(result,1,1);Append("Salvo em: "+output);
                Outcome(result+"\n\n"+(both?"Arquivos: ":"Arquivo: ")+output,partial?MessageBoxIcon.Warning:MessageBoxIcon.Information);
            }
        }catch(OperationCanceledException){
            progress.Style=ProgressBarStyle.Continuous;progress.Value=0;
            SetStatus("Geração cancelada.");
            Append("Geração cancelada. Os arquivos .zim já concluídos foram preservados.");
            Append("Use o mesmo link e pasta se quiser gerar novamente.");
        }catch(Exception e){
            progress.Style=ProgressBarStyle.Continuous;progress.Value=0;SetStatus("Não concluído. Confira os detalhes.");Append(e.Message);
            Outcome(setup?"As dependências não ficaram prontas. Confira o histórico.":both?"Não foi possível concluir os dois ZIM. Arquivos já verificados foram preservados. Confira o histórico.":"Não foi possível concluir o ZIM. Confira o histórico.",MessageBoxIcon.Warning);
        }
        finally{
            if(generation!=null){generation.Dispose();generation=null;}
            Busy(false);
        }
    }
    void Outcome(string text,MessageBoxIcon icon){MessageBox.Show(this,text,"ZimPLAY 1.3.6",MessageBoxButtons.OK,icon);}
    [STAThread] static int Main(string[] args){
        if(args.Length!=0 && args[0]==JobWorker)return WorkerMain(args);
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new MainForm());return 0;
    }
}
