package app.linkora.nearby;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Bounded binary frame format over an authenticated OS-paired RFCOMM connection. */
public final class Frames {
    public static final int MAX_FILE=8*1024*1024, MAX_TEXT=32*1024, MAGIC=0x4c4b3032;
    public static final int TEXT=1, FILE=2;
    public static final class Packet {
        public final int kind; public final String name; public final byte[] body;
        Packet(int kind,String name,byte[] body){this.kind=kind;this.name=name;this.body=body;}
    }
    private static byte[] sha(byte[] bytes) throws IOException {try{return MessageDigest.getInstance("SHA-256").digest(bytes);}catch(NoSuchAlgorithmException e){throw new IOException(e);}}
    public static void write(DataOutputStream out,int kind,String name,byte[] data)throws IOException{
        byte[] n=name.getBytes(StandardCharsets.UTF_8);validate(kind,n.length,data.length);
        out.writeInt(MAGIC);out.writeByte(kind);out.writeShort(n.length);out.writeInt(data.length);out.write(n);out.write(sha(data));out.write(data);out.flush();
    }
    public static Packet read(DataInputStream in)throws IOException{
        if(in.readInt()!=MAGIC)throw new IOException("Unknown Linkora frame");int kind=in.readUnsignedByte(),n=in.readUnsignedShort(),size=in.readInt();validate(kind,n,size);
        byte[] name=new byte[n],digest=new byte[32],data=new byte[size];in.readFully(name);in.readFully(digest);in.readFully(data);
        if(!MessageDigest.isEqual(digest,sha(data)))throw new IOException("Checksum mismatch");return new Packet(kind,new String(name,StandardCharsets.UTF_8),data);
    }
    private static void validate(int kind,int name,int len)throws IOException{
        if(kind!=TEXT&&kind!=FILE)throw new IOException("Unknown packet type");if(name<0||name>1024||len<0||len>(kind==TEXT?MAX_TEXT:MAX_FILE)||kind==TEXT&&name!=0||kind==FILE&&name==0)throw new IOException("Invalid packet size");
    }
}
