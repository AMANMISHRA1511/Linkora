package app.linkora.nearby;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.bluetooth.*;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.view.View;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Foreground-only, OS-paired Bluetooth Classic text and file client. */
public class MainActivity extends Activity {
    private static final UUID SERVICE=UUID.fromString("e95dcf16-01c5-4fb1-a37e-b17574f1bade");
    private final ExecutorService io=Executors.newCachedThreadPool();private final Object writeLock=new Object();
    private BluetoothAdapter adapter;private BluetoothDevice peer;private volatile BluetoothSocket socket;private volatile BluetoothServerSocket listener;private volatile int generation;private volatile boolean connected;
    private TextView status,history,chosen;private EditText input;private Button send,share,save;private File latest;private String latestName;private int lastReceive=0;
    private int dp(float v){return (int)(v*getResources().getDisplayMetrics().density+.5f);}
    private TextView label(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,dp(7),0,dp(7));return t;}
    private Button button(String title,View.OnClickListener l){Button b=new Button(this);b.setText(title);b.setAllCaps(false);b.setOnClickListener(l);return b;}
    @Override public void onCreate(Bundle b){super.onCreate(b);BluetoothManager manager=getSystemService(BluetoothManager.class);adapter=manager==null?null:manager.getAdapter();
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(22),dp(35),dp(22),dp(30));root.setBackgroundColor(Color.rgb(247,248,254));scroll.addView(root);setContentView(scroll);
        TextView brand=label("linkora.",34,0xff6548ed);brand.setTypeface(null,Typeface.BOLD);root.addView(brand);root.addView(label("Nearby / offline",25,0xff111c3b));root.addView(label("Direct Bluetooth chat and files. No SIM or internet required. Pair both devices in Android Settings first.",15,0xff505b73));
        root.addView(button("Wi-Fi Direct (offline encrypted)",v->startActivity(new Intent(this,WifiDirectActivity.class))));
        status=label("Disconnected",17,0xff6548ed);root.addView(status);chosen=label("No paired device selected",14,0xff111c3b);root.addView(chosen);
        root.addView(button("Open Bluetooth settings",v->startActivity(new Intent(Settings.ACTION_BLUETOOTH_SETTINGS))));root.addView(button("Select paired device",v->choose()));root.addView(button("Listen for selected device (60 s)",v->openLink(true)));root.addView(button("Connect to selected device",v->openLink(false)));root.addView(button("Disconnect",v->disconnect("Disconnected")));
        history=label("Messages appear here after a connection is established.",15,0xff111c3b);history.setMinHeight(dp(120));root.addView(history);input=new EditText(this);input.setHint("Write an offline message");input.setSingleLine(false);root.addView(input);
        send=button("Send message",v->sendText());root.addView(send);share=button("Share file (up to 8 MiB)",v->{if(connected){Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,20);}});root.addView(share);save=button("Save latest received file",v->{if(latest!=null){Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/octet-stream").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,latestName);startActivityForResult(i,21);}});root.addView(save);save.setEnabled(false);setStatus("Disconnected",false);
    }
    private boolean allowed(){if(adapter==null){setStatus("Bluetooth is unavailable on this device",false);return false;}if(Build.VERSION.SDK_INT>=31&&checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT},7);return false;}if(!adapter.isEnabled()){setStatus("Enable Bluetooth in Settings",false);return false;}return true;}
    private void choose(){if(!allowed())return;ArrayList<BluetoothDevice> list=new ArrayList<>(adapter.getBondedDevices());if(list.isEmpty()){setStatus("No paired devices. Pair in Android Settings first.",false);return;}String[] names=new String[list.size()];for(int i=0;i<list.size();i++){BluetoothDevice d=list.get(i);names[i]=d.getName()+" / "+d.getAddress();}new AlertDialog.Builder(this).setTitle("Select a trusted paired device").setItems(names,(dialog,i)->{disconnect("Disconnected");peer=list.get(i);chosen.setText(names[i]);}).show();}
    private void setStatus(String s,boolean active){status.setText(s);send.setEnabled(active);share.setEnabled(active);}
    private void append(String s){String prev=history.getText().toString();if(prev.length()>12000)prev=prev.substring(prev.length()-10000);history.setText(prev+"\n"+s);}
    private void disconnect(String reason){generation++;connected=false;BluetoothSocket old=socket;BluetoothServerSocket ls=listener;socket=null;listener=null;try{if(old!=null)old.close();}catch(IOException ignored){}try{if(ls!=null)ls.close();}catch(IOException ignored){}setStatus(reason,false);}
    private void openLink(boolean listen){if(!allowed()||peer==null){if(peer==null)setStatus("Select a paired device first",false);return;}disconnect(listen?"Waiting for selected device…":"Connecting…");final int g=generation;final BluetoothDevice selected=peer;
        io.execute(()->{BluetoothSocket s=null;BluetoothServerSocket srv=null;try{
            if(listen){srv=adapter.listenUsingRfcommWithServiceRecord("Linkora Nearby",SERVICE);if(g!=generation){srv.close();return;}listener=srv;s=srv.accept(60000);srv.close();listener=null;if(!s.getRemoteDevice().getAddress().equals(selected.getAddress())){s.close();throw new IOException("Connection from an unselected device denied");}}
            else{s=selected.createRfcommSocketToServiceRecord(SERVICE);if(g!=generation){s.close();return;}socket=s;s.connect();}
            if(g!=generation){s.close();return;}socket=s;connected=true;runOnUiThread(()->{if(g==generation)setStatus("Connected via Bluetooth",true);});DataInputStream in=new DataInputStream(new BufferedInputStream(s.getInputStream()));while(g==generation){Frames.Packet p=Frames.read(in);if(p.kind==Frames.TEXT){String text=new String(p.body,StandardCharsets.UTF_8);runOnUiThread(()->{if(g==generation)append("Friend: "+text);});}else{File dir=new File(getFilesDir(),"received");if(!dir.exists()&&!dir.mkdirs())throw new IOException("Storage unavailable");File f=File.createTempFile("received-",".bin",dir);try(FileOutputStream out=new FileOutputStream(f)){out.write(p.body);}String name=p.name.replaceAll("[\\\\/]","_");runOnUiThread(()->{if(g!=generation){f.delete();return;}if(latest!=null)latest.delete();latest=f;latestName=name;save.setEnabled(true);append("Received verified file: "+name+" ("+p.body.length+" bytes)");});}}
        }catch(Exception e){runOnUiThread(()->{if(g==generation)disconnect("Connection ended: "+(e.getMessage()==null?"Bluetooth error":e.getMessage()));});}finally{try{if(srv!=null)srv.close();}catch(IOException ignored){}try{if(s!=null)s.close();}catch(IOException ignored){}}});
    }
    private void transmit(int kind,String name,byte[] data,String report){final int g=generation;final BluetoothSocket s=socket;if(!connected||s==null){setStatus("Not connected",false);return;}io.execute(()->{try{synchronized(writeLock){if(g!=generation)throw new IOException("Session ended");Frames.write(new DataOutputStream(s.getOutputStream()),kind,name,data);}runOnUiThread(()->{if(g==generation)append(report);});}catch(Exception e){runOnUiThread(()->{if(g==generation)disconnect("Send failed: "+e.getMessage());});}});}
    private void sendText(){String text=input.getText().toString().trim();if(text.isEmpty())return;byte[] data=text.getBytes(StandardCharsets.UTF_8);if(data.length>Frames.MAX_TEXT){append("Message too large");return;}transmit(Frames.TEXT,"",data,"Sent: "+text);input.setText("");}
    @Override protected void onActivityResult(int code,int result,Intent data){super.onActivityResult(code,result,data);if(result!=RESULT_OK||data==null||data.getData()==null)return;Uri uri=data.getData();if(code==20){String name="file";try(Cursor cursor=getContentResolver().query(uri,null,null,null,null)){if(cursor!=null&&cursor.moveToFirst()){int idx=cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);if(idx>=0)name=cursor.getString(idx);}}catch(Exception ignored){}final String title=name==null?"file":name;final int g=generation;io.execute(()->{try(InputStream in=getContentResolver().openInputStream(uri);ByteArrayOutputStream bytes=new ByteArrayOutputStream()){if(in==null)throw new IOException("Cannot open file");byte[] buf=new byte[16384];int n;while((n=in.read(buf))!=-1){if(bytes.size()+n>Frames.MAX_FILE)throw new IOException("File exceeds 8 MiB");bytes.write(buf,0,n);}byte[] body=bytes.toByteArray();runOnUiThread(()->{if(g==generation)transmit(Frames.FILE,title,body,"Sent file: "+title);});}catch(Exception e){runOnUiThread(()->append("File failed: "+e.getMessage()));}});}else if(code==21&&latest!=null){try(InputStream in=new FileInputStream(latest);OutputStream out=getContentResolver().openOutputStream(uri)){if(out==null)throw new IOException("Cannot open destination");byte[] buf=new byte[16384];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);append("File saved");}catch(IOException e){append("Save failed: "+e.getMessage());}}}
    @Override protected void onDestroy(){disconnect("Disconnected");io.shutdownNow();if(latest!=null)latest.delete();super.onDestroy();}
}
