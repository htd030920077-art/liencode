package vn.liencode.mobile;
import android.app.*;
import android.os.*;
import android.content.*;
import android.net.Uri;
import android.graphics.Color;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class MainActivity extends Activity {
    private WebView web;
    private TextView location;
    private String server="", pendingExport;
    private boolean loadingError=false;
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private String origin(String value) {
        Uri u=Uri.parse(value);
        if(!"https".equalsIgnoreCase(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null) return "";
        int port=u.getPort();
        return "https://"+u.getHost().toLowerCase(java.util.Locale.ROOT)+(port==-1||port==443?"":":"+port);
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(Color.parseColor("#10151E"));
        if(Build.VERSION.SDK_INT>=35) root.setOnApplyWindowInsetsListener((v,insets)->{android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars());v.setPadding(i.left,i.top,i.right,i.bottom);return insets;});
        LinearLayout bar=new LinearLayout(this);bar.setOrientation(LinearLayout.HORIZONTAL);bar.setGravity(Gravity.CENTER_VERTICAL);bar.setPadding(dp(12),dp(5),dp(8),dp(5));
        location=new TextView(this);location.setTextColor(Color.parseColor("#A6B5C8"));location.setTextSize(12);location.setMaxLines(2);
        bar.addView(location,new LinearLayout.LayoutParams(0,dp(44),1));
        Button settings=new Button(this);settings.setText("Máy chủ");settings.setOnClickListener(v->configure());bar.addView(settings);
        Button reload=new Button(this);reload.setText("↻");reload.setContentDescription("Tải lại");reload.setOnClickListener(v->openServer());bar.addView(reload);
        root.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        web=new WebView(this);web.setBackgroundColor(Color.parseColor("#10151E"));root.addView(web,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.addJavascriptInterface(new ExportBridge(),"LienCodeNative");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){
                Uri u=request.getUrl();
                if(!request.isForMainFrame()) return true;
                if(server.equals(origin(u.toString()))) return false;
                if("https".equalsIgnoreCase(u.getScheme())){try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(ActivityNotFoundException ignored){}}
                return true;
            }
            @Override public void onReceivedError(WebView view,WebResourceRequest req,WebResourceError error){
                if(req.isForMainFrame()&&!loadingError){loadingError=true;new AlertDialog.Builder(MainActivity.this).setTitle("Không kết nối được").setMessage("Kiểm tra máy chủ, mạng và chứng chỉ HTTPS.").setPositiveButton("Cấu hình",(d,w)->configure()).setNegativeButton("Đóng",null).show();}
            }
        });
        server=origin(getPreferences(MODE_PRIVATE).getString("server",""));
        if(server.isEmpty()){location.setText("Chưa kết nối");configure();}else openServer();
    }
    private void configure(){
        EditText input=new EditText(this);input.setSingleLine(true);input.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);input.setHint("https://ai.tenmien.com");input.setText(server);
        AlertDialog d=new AlertDialog.Builder(this).setTitle("Địa chỉ máy chủ LienCode").setMessage("Nhập địa chỉ HTTPS của máy chủ đã cài LienCode. App Android không chạy AI trực tiếp trên điện thoại.").setView(input).setPositiveButton("Kết nối",null).setNegativeButton("Hủy",null).create();
        d.setOnShowListener(x->d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{String candidate=origin(input.getText().toString().trim());if(candidate.isEmpty()){input.setError("Cần địa chỉ HTTPS hợp lệ");return;}if(!candidate.equals(server)){web.stopLoading();web.clearHistory();}server=candidate;getPreferences(MODE_PRIVATE).edit().putString("server",server).apply();d.dismiss();openServer();}));d.show();
    }
    private void openServer(){if(server.isEmpty()){configure();return;}loadingError=false;location.setText(server);web.loadUrl(server+"/");}
    private class ExportBridge {
        @JavascriptInterface public void saveCheckpoint(String json){
            if(json==null||json.length()>1000000)return;
            runOnUiThread(()->{if(!server.equals(origin(web.getUrl()==null?"":web.getUrl())))return;pendingExport=json;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.setType("application/json");i.addCategory(Intent.CATEGORY_OPENABLE);i.putExtra(Intent.EXTRA_TITLE,"liencode-checkpoint.json");startActivityForResult(i,42);});
        }
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==42&&result==RESULT_OK&&data!=null&&pendingExport!=null){
            try(OutputStream out=getContentResolver().openOutputStream(data.getData())){out.write(pendingExport.getBytes(StandardCharsets.UTF_8));Toast.makeText(this,"Đã lưu checkpoint",Toast.LENGTH_SHORT).show();}
            catch(Exception e){Toast.makeText(this,"Không lưu được checkpoint",Toast.LENGTH_LONG).show();}
        }
        pendingExport=null;
    }
    @Override public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
}
