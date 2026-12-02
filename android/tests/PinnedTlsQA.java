import app.linkora.nearby.*;
import javax.net.ssl.*;
import java.io.*;
import java.net.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.concurrent.*;
public final class PinnedTlsQA {
    static KeyStore load(String f)throws Exception{KeyStore ks=KeyStore.getInstance("PKCS12");try(InputStream in=new FileInputStream(f)){ks.load(in,"testpass123".toCharArray());}return ks;}
    static String pin(KeyStore ks)throws Exception{return PinnedTls.fingerprint((X509Certificate)ks.getCertificate("device"));}
    static void run(KeyStore host,KeyStore client,String hostPin,String clientPin,boolean expect)throws Exception {
        SSLContext sc=PinnedTls.context(host,"testpass123".toCharArray(),clientPin),cc=PinnedTls.context(client,"testpass123".toCharArray(),hostPin);
        try(SSLServerSocket listener=(SSLServerSocket)sc.getServerSocketFactory().createServerSocket(0,1,InetAddress.getLoopbackAddress())){listener.setNeedClientAuth(true);listener.setSoTimeout(5000);ExecutorService ex=Executors.newSingleThreadExecutor();Future<Boolean> f=ex.submit(()->{try(SSLSocket s=(SSLSocket)listener.accept()){PinnedTls.configure(s);s.setSoTimeout(5000);s.startHandshake();Frames.Packet p=Frames.read(new DataInputStream(s.getInputStream()));Frames.write(new DataOutputStream(s.getOutputStream()),p.kind,p.name,p.body);return true;}catch(IOException e){return false;}});boolean result=false;try(SSLSocket c=(SSLSocket)cc.getSocketFactory().createSocket(InetAddress.getLoopbackAddress(),listener.getLocalPort())){PinnedTls.configure(c);c.setSoTimeout(5000);c.startHandshake();byte[] data=new byte[256*1024];new SecureRandom().nextBytes(data);Frames.write(new DataOutputStream(c.getOutputStream()),Frames.FILE,"example.bin",data);Frames.Packet p=Frames.read(new DataInputStream(c.getInputStream()));result=java.util.Arrays.equals(data,p.body);}catch(IOException e){result=false;}try{if(result!=expect||f.get(10,TimeUnit.SECONDS)!=expect)throw new AssertionError("Unexpected TLS result");}finally{ex.shutdownNow();}}
    }
    public static void main(String[] a)throws Exception{KeyStore host=load(a[0]),client=load(a[1]),other=load(a[2]);run(host,client,pin(host),pin(client),true);run(host,client,pin(other),pin(client),false);run(host,other,pin(host),pin(client),false);System.out.println("PASS: actual mutual TLS socket, verified 256 KiB binary round trip, wrong server and client certificate pins rejected");}
}
