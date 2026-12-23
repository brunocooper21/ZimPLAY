using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly:System.Reflection.AssemblyTitle("Site para ZIM")]
[assembly:System.Reflection.AssemblyProduct("Site para ZIM")]
[assembly:System.Reflection.AssemblyFileVersion("1.2.0.0")]
[assembly:System.Reflection.AssemblyVersion("1.2.0.0")]

sealed class MainForm : Form
{
    readonly TextBox url = new TextBox(), destination = new TextBox(), log = new TextBox();
    readonly Button browse = new Button(), install = new Button(), run = new Button(), open = new Button();
    readonly Label status = new Label();
    readonly ProgressBar progress = new ProgressBar();
    readonly CheckBox deno = new CheckBox();
    readonly string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    readonly string app = AppDomain.CurrentDomain.BaseDirectory;
    string Venv { get { return Path.Combine(local, "SiteParaZIM", "runtime-v1"); } }
    string EnvPython { get { return Path.Combine(Venv, "Scripts", "python.exe"); } }
    string Winget { get { return Path.Combine(local, "Microsoft", "WindowsApps", "winget.exe"); } }
    string Deno { get { return Path.Combine(local, "Microsoft", "WinGet", "Links", "deno.exe"); } }
    string Settings { get { return Path.Combine(local, "SiteParaZIMPublico", "destino.txt"); } }
    bool busy, completed, partial;
    string output;
    static readonly string[] packages = {"libzim==4.1.0","beautifulsoup4==4.15.0","openpyxl==3.1.5","defusedxml==0.7.1","imageio-ffmpeg==0.8.2","yt-dlp[default]==2026.12.12"};
    const string Imports = "import libzim, bs4, openpyxl, yt_dlp, defusedxml, imageio_ffmpeg; assert openpyxl.DEFUSEDXML";
    const string PythonCheck = "import sys; assert (3,11)<=sys.version_info[:2]<=(3,15) and sys.maxsize>2**32; import venv,ensurepip";
    public MainForm()
    {
        Text="Site para ZIM 1.2 • Edição pública"; Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath); Font=new Font("Segoe UI",10); ClientSize=new Size(750, 520);
        MinimumSize=new Size(700, 500); StartPosition=FormStartPosition.CenterScreen; BackColor=Color.FromArgb(245,248,247);
        AutoScaleMode=AutoScaleMode.Font;
        var container=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(22),ColumnCount=1,RowCount=10};
        container.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        foreach(int h in new[]{47,22,34,26,37,46,26,30,24}) container.RowStyles.Add(new RowStyle(SizeType.Absolute,h));
        container.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        var title=new Label{Text="Site para ZIM",Font=new Font("Segoe UI",22,FontStyle.Bold),Dock=DockStyle.Fill,ForeColor=Color.FromArgb(18,65,56)};
        container.Controls.Add(title,0,0);
        container.Controls.Add(new Label{Text="Link do site público",Dock=DockStyle.Fill},0,1);
        url.Dock=DockStyle.Fill; container.Controls.Add(url,0,2);
        container.Controls.Add(new Label{Text="Local do arquivo .zim",Dock=DockStyle.Fill,TextAlign=ContentAlignment.BottomLeft},0,3);
        var path=new TableLayoutPanel{ColumnCount=2,Dock=DockStyle.Fill};
        path.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));path.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,110));
        destination.Dock=DockStyle.Fill; path.Controls.Add(destination,0,0);
        browse.Text="Escolher…"; browse.Dock=DockStyle.Fill;path.Controls.Add(browse,1,0);
        container.Controls.Add(path,0,4);
        var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false,Padding=new Padding(0,4,0,0)};
        ButtonStyle(install,"Instalar dependências",171); ButtonStyle(run,"Gerar arquivo .zim",153); ButtonStyle(open,"Abrir local",106);
        run.BackColor=Color.FromArgb(24,95,77);run.ForeColor=Color.White;run.FlatAppearance.BorderSize=0;
        actions.Controls.Add(install);actions.Controls.Add(run);actions.Controls.Add(open);container.Controls.Add(actions,0,5);
        deno.Text="Incluir Deno (recomendado para vídeos do YouTube)";deno.Checked=true;deno.Dock=DockStyle.Fill;
        container.Controls.Add(deno,0,6);
        progress.Dock=DockStyle.Fill;progress.Margin=new Padding(4,6,4,6);container.Controls.Add(progress,0,7);
        status.Text="Escolha uma pasta e informe o link.";status.Dock=DockStyle.Fill;status.AutoEllipsis=true;container.Controls.Add(status,0,8);
        log.Multiline=true;log.ReadOnly=true;log.WordWrap=true;log.ScrollBars=ScrollBars.Vertical;log.Dock=DockStyle.Fill;
        log.BackColor=Color.White;container.Controls.Add(log,0,9);Controls.Add(container);
        try { if(File.Exists(Settings)) destination.Text=File.ReadAllText(Settings,Encoding.UTF8).Trim(); } catch(IOException){}
        if(!Directory.Exists(destination.Text)) destination.Text=Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        browse.Click+=(a,b)=>Choose();
        open.Click+=(a,b)=> { try { if(Directory.Exists(destination.Text)) Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),Arg(destination.Text)); else SetStatus("Escolha uma pasta existente."); } catch(Exception e){SetStatus(e.Message);} };
        install.Click+=async(a,b)=>await Start(true);
        run.Click+=async(a,b)=>await Start(false);
        FormClosing+=(a,b)=> { if(busy){ b.Cancel=true; MessageBox.Show(this,"Aguarde a etapa em andamento terminar antes de fechar.","Site para ZIM"); } };
        Append("Use somente conteúdo público que você tenha autorização para arquivar. O arquivo final abre no Kiwix.");
    }
    static void ButtonStyle(Button b,string label,int width){b.Text=label;b.Width=width;b.Height=33;b.FlatStyle=FlatStyle.Flat;b.Margin=new Padding(3,2,8,1);}
    void Choose()
    {
        using(var d=new FolderBrowserDialog()){d.Description="Escolha onde salvar os arquivos .zim"; if(Directory.Exists(destination.Text))d.SelectedPath=destination.Text;if(d.ShowDialog(this)==DialogResult.OK)destination.Text=d.SelectedPath;}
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
    void Busy(bool b){busy=b;browse.Enabled=install.Enabled=run.Enabled=open.Enabled=deno.Enabled=!b;url.ReadOnly=destination.ReadOnly=b;}
    static string Arg(string s)
    {
        var b=new StringBuilder("\""); int slash=0;
        foreach(char c in s){if(c=='\\'){slash++;continue;} if(c=='"'){b.Append('\\',slash*2+1);}else{b.Append('\\',slash);}b.Append(c);slash=0;}
        b.Append('\\',slash*2);return b.Append('"').ToString();
    }
    int ProcessRun(string exe,IEnumerable<string> args,Action<string> receive=null,string token=null,int timeout=0)
    {
        var si=new ProcessStartInfo(exe,String.Join(" ",args.Select(Arg))) {UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8,WorkingDirectory=app};
        si.EnvironmentVariables["PYTHONUTF8"]="1";
        si.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        if(File.Exists(Deno))si.EnvironmentVariables["PATH"]=Path.GetDirectoryName(Deno)+";"+si.EnvironmentVariables["PATH"];
        if(token!=null)si.EnvironmentVariables["ZIM_PROGRESS_TOKEN"]=token;
        using(var p=new Process{StartInfo=si}){
            p.OutputDataReceived+=(o,e)=>{if(e.Data!=null && receive!=null)receive(e.Data);};
            p.ErrorDataReceived+=(o,e)=>{if(e.Data!=null && receive!=null)receive(e.Data);};
            p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
            if(timeout>0 && !p.WaitForExit(timeout)){try{p.Kill();}catch(InvalidOperationException){} return -1;}
            p.WaitForExit();return p.ExitCode;
        }
    }
    bool TryProbe(string p,string code,string first=null)
    {
        try{return File.Exists(p) && ProcessRun(p,(first==null?new string[0]:new[]{first}).Concat(new[]{"-I","-c",code}),timeout:18000)==0;}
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
    void InstallDeps(bool includeDeno)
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
    void Engine(string address,string path)
    {
        Stage("Verificando dependências…");
        if(!TryProbe(EnvPython,Imports))throw new InvalidOperationException("Clique em Instalar dependências antes de gerar.");
        var token="__ZIM_"+Guid.NewGuid().ToString("N")+"__";
        string result=null;bool isPartial=false;
        int code=ProcessRun(EnvPython,new[]{"-I","-u",Path.Combine(app,"motor.py"),"--url",address,"--dest",path},line=>{
            if(!line.StartsWith(token,StringComparison.Ordinal)){Line(line);return;}
            try {
                var d=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(line.Substring(token.Length));
                string stage=(string)d["stage"],detail=(string)d["detail"];int done=(int)d["done"],total=(int)d["total"];
                string label=stage=="site"?"Leitura do site":stage=="recursos"?"Download de recursos":stage=="media"?"Download e conversão":stage=="montagem"?"Montagem do ZIM":"Verificação";
                if(stage=="concluido"||stage=="parcial"){result=detail;isPartial=stage=="parcial";}
                else Ui(()=>ShowProgress(label+"  |  "+detail,done,total));
            }catch(Exception){Line("Aviso: indicador de etapa não pôde ser lido.");}
        },token);
        if(code!=0)throw new InvalidOperationException("A geração não terminou. Veja os detalhes no histórico e na pasta de diagnóstico indicada.");
        if(result==null || !File.Exists(result) || !String.Equals(CanonicalDir(Path.GetDirectoryName(Path.GetFullPath(result))),CanonicalDir(path),StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Não foi possível confirmar o arquivo na pasta escolhida. Confira o histórico.");
        output=result;partial=isPartial;completed=true;
    }
    static string CanonicalDir(string path){return Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar,Path.AltDirectorySeparatorChar);}
    async Task Start(bool setup)
    {
        if(busy)return;
        string path=destination.Text.Trim(),address=url.Text.Trim();
        bool includeDeno=deno.Checked;
        if(!setup){
            if(!Directory.Exists(path)){SetStatus("Escolha uma pasta de destino existente.");return;}
            if(address.Length>4096){SetStatus("O endereço está longo demais.");return;}
            if(!address.Contains("://"))address="https://"+address;
            Uri u;
            if(!Uri.TryCreate(address,UriKind.Absolute,out u) || (u.Scheme!="http"&&u.Scheme!="https") || u.Host.Length==0 || u.UserInfo.Length!=0){SetStatus("Informe um link HTTP ou HTTPS sem usuário ou senha.");return;}
            address=u.AbsoluteUri;path=Path.GetFullPath(path);
        }
        if(setup && MessageBox.Show(this,"Instalar os componentes no seu perfil de usuário? A primeira vez precisa de internet.","Dependências",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        log.Clear(); completed=false;partial=false;output=null;Busy(true);
        try {
            if(setup)await Task.Run(()=>InstallDeps(includeDeno));
            else {
                try{Directory.CreateDirectory(Path.GetDirectoryName(Settings));File.WriteAllText(Settings,path,Encoding.UTF8);}catch(IOException){}
                await Task.Run(()=>Engine(address,path));
            }
            if(setup){
                bool denoPending=includeDeno&&!File.Exists(Deno)&&!HasDenoOnPath();
                string message=denoPending?"As dependências do ZIM estão prontas, mas o Deno ainda não foi localizado. Reabra o programa antes de testar vídeos do YouTube.":"Dependências verificadas. Você já pode gerar o ZIM.";
                ShowProgress(message,1,1);
                Outcome(message,denoPending?MessageBoxIcon.Warning:MessageBoxIcon.Information);
            }else if(completed){
                string result=partial?"ZIM parcial. Confira o relatório antes de usá-lo.":"ZIM gerado e verificado.";
                ShowProgress(result,1,1);Append("Salvo em: "+output);
                Outcome(result+"\n\nArquivo: "+output,partial?MessageBoxIcon.Warning:MessageBoxIcon.Information);
            }
        }catch(Exception e){
            progress.Style=ProgressBarStyle.Continuous;progress.Value=0;SetStatus("Não concluído. Confira os detalhes.");Append(e.Message);
            Outcome(setup?"As dependências não ficaram prontas. Confira o histórico.":"Não foi possível concluir o ZIM. Confira o histórico.",MessageBoxIcon.Warning);
        }
        finally{Busy(false);}
    }
    void Outcome(string text,MessageBoxIcon icon){MessageBox.Show(this,text,"Site para ZIM 1.2 • Edição pública",MessageBoxButtons.OK,icon);}
    [STAThread] static void Main(){Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new MainForm());}
}
