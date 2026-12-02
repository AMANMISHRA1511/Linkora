package app.linkora.tv;

import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.text.InputType;
import android.webkit.*;
import android.widget.*;
import java.net.URI;

/** TV browser shell: only the explicitly chosen HTTPS server, no privileged JS bridge. */
public class TvActivity extends Activity {
    private WebView web;
    private String origin;
    @Override public void onCreate(Bundle state){super.onCreate(state);showConnect();}
    private void showConnect(){
        if(web!=null){web.destroy();web=null;}
        LinearLayout layout=new LinearLayout(this);layout.setOrientation(LinearLayout.VERTICAL);layout.setPadding(60,45,60,45);
        TextView title=new TextView(this);title.setText("Linkora TV | Watch together");title.setTextSize(30);layout.addView(title);
        TextView note=new TextView(this);note.setText("Enter your trusted Linkora HTTPS server. Sign in and open Tools > Cast to TV or computer > Cast / receive, or join an approved view-only meeting. Camera, microphone and remote OS control are not enabled.");note.setTextSize(20);layout.addView(note);
        EditText address=new EditText(this);address.setHint("https://your-linkora-server");address.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);layout.addView(address);
        Button connect=new Button(this);connect.setText("Connect to server");layout.addView(connect);connect.setOnClickListener(v->{try{URI u=new URI(address.getText().toString().trim());if(!"https".equalsIgnoreCase(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||(u.getPath()!=null&&!u.getPath().isEmpty()&&!u.getPath().equals("/")))throw new Exception();origin="https://"+u.getRawAuthority();openWeb();}catch(Exception e){address.setError("Use an HTTPS origin without a path, user information or query");}});setContentView(layout);connect.requestFocus();
    }
    private boolean allowed(Uri u){try{URI parsed=new URI(u.toString());URI expected=new URI(origin);return "https".equalsIgnoreCase(parsed.getScheme())&&expected.getHost().equalsIgnoreCase(parsed.getHost())&&(expected.getPort()<0?443:expected.getPort())==(parsed.getPort()<0?443:parsed.getPort())&&parsed.getUserInfo()==null;}catch(Exception e){return false;}}
    private void openWeb(){
        web=new WebView(this);WebSettings settings=web.getSettings();settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);settings.setMediaPlaybackRequiresUserGesture(false);settings.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest request){return !allowed(request.getUrl());}@Override public void onReceivedSslError(WebView w,SslErrorHandler handler,android.net.http.SslError e){handler.cancel();}});
        web.setWebChromeClient(new WebChromeClient(){@Override public void onPermissionRequest(PermissionRequest request){request.deny();}});
        web.setDownloadListener((url,agent,disposition,mime,length)->Toast.makeText(this,"Download files on your phone or computer",Toast.LENGTH_SHORT).show());
        setContentView(web);web.loadUrl(origin+"/?tv=1");web.requestFocus();
    }
    @Override public void onBackPressed(){if(web!=null){showConnect();}else super.onBackPressed();}
    @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}
