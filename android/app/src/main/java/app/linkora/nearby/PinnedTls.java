package app.linkora.nearby;
import javax.net.ssl.*;
import java.security.*;
import java.security.cert.*;
import java.util.Locale;

/** Mutual TLS with manually verified certificate pins. No trust-all fallback. */
public final class PinnedTls {
    public static String fingerprint(X509Certificate cert) throws GeneralSecurityException {
        byte[] hash=MessageDigest.getInstance("SHA-256").digest(cert.getEncoded());StringBuilder b=new StringBuilder();for(byte x:hash)b.append(String.format(Locale.ROOT,"%02x",x&255));return b.toString();
    }
    public static SSLContext context(KeyStore identity,char[] password,String expected) throws GeneralSecurityException {
        String pin=expected.replace(":", "").replace(" ", "").toLowerCase(Locale.ROOT);
        if(!pin.matches("[0-9a-f]{64}"))throw new GeneralSecurityException("Enter the other device's complete SHA-256 fingerprint");
        KeyManagerFactory km=KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());km.init(identity,password);
        X509TrustManager trust=new X509TrustManager(){
            private void check(X509Certificate[] chain)throws CertificateException {if(chain==null||chain.length==0)throw new CertificateException("Missing peer certificate");try{chain[0].checkValidity();if(!MessageDigest.isEqual(fingerprint(chain[0]).getBytes(java.nio.charset.StandardCharsets.US_ASCII),pin.getBytes(java.nio.charset.StandardCharsets.US_ASCII)))throw new CertificateException("Peer fingerprint mismatch");}catch(GeneralSecurityException e){throw new CertificateException(e);}}
            public void checkClientTrusted(X509Certificate[] chain,String auth)throws CertificateException{check(chain);}
            public void checkServerTrusted(X509Certificate[] chain,String auth)throws CertificateException{check(chain);}
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
        };
        SSLContext c=SSLContext.getInstance("TLS");c.init(km.getKeyManagers(),new TrustManager[]{trust},new SecureRandom());return c;
    }
    public static void configure(SSLSocket socket){socket.setEnabledProtocols(java.util.Arrays.stream(socket.getSupportedProtocols()).filter(p->p.equals("TLSv1.3")||p.equals("TLSv1.2")).toArray(String[]::new));}
}
