import app.linkora.nearby.Frames;
import java.io.*;import java.net.*;import java.nio.charset.StandardCharsets;import java.util.*;
public class FrameQA {
 public static void main(String[] args)throws Exception{
  byte[] data=new byte[300000];new Random(42).nextBytes(data);
  try(ServerSocket server=new ServerSocket(0);Socket a=new Socket("127.0.0.1",server.getLocalPort());Socket b=server.accept()){
   Thread writer=new Thread(()->{try{Frames.write(new DataOutputStream(a.getOutputStream()),Frames.TEXT,"","Offline hello".getBytes(StandardCharsets.UTF_8));Frames.write(new DataOutputStream(a.getOutputStream()),Frames.FILE,"file.bin",data);}catch(Exception e){throw new RuntimeException(e);}});writer.start();DataInputStream in=new DataInputStream(b.getInputStream());Frames.Packet text=Frames.read(in),file=Frames.read(in);writer.join();if(!new String(text.body,StandardCharsets.UTF_8).equals("Offline hello")||!Arrays.equals(file.body,data)||!file.name.equals("file.bin"))throw new AssertionError();
  }
  ByteArrayOutputStream raw=new ByteArrayOutputStream();Frames.write(new DataOutputStream(raw),Frames.FILE,"x.bin",data);byte[] corrupt=raw.toByteArray();corrupt[corrupt.length-1]^=1;try{Frames.read(new DataInputStream(new ByteArrayInputStream(corrupt)));throw new AssertionError("Tamper accepted");}catch(IOException expected){}
  try{Frames.write(new DataOutputStream(new ByteArrayOutputStream()),Frames.TEXT,"",new byte[Frames.MAX_TEXT+1]);throw new AssertionError("Oversize accepted");}catch(IOException expected){}
  System.out.println("PASS: Android shared JVM frame codec, text and 300 KB file round-trip over sockets, corruption and oversize rejection. Bluetooth radio not tested.");
 }
}
