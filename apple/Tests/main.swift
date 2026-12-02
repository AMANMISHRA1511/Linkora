import Foundation
let text=NearbyPacket(kind:.text,name:"",body:Data("hello nearby".utf8))
let decoded=try NearbyPacket.decode(text.encode());precondition(decoded.body==text.body)
let file=NearbyPacket(kind:.file,name:"data.bin",body:Data(repeating:42,count:250000));let received=try NearbyPacket.decode(file.encode());precondition(received.body==file.body && received.name==file.name)
do{_ = try NearbyPacket(kind:.file,name:"../danger",body:Data()).encode();fatalError("Traversal accepted")}catch{}
do{_ = try NearbyPacket(kind:.file,name:"big",body:Data(count:NearbyPacket.maxFile+1)).encode();fatalError("Oversized packet accepted")}catch{}
print("PASS: Apple shared Swift packet codec, UTF-8 text, 250 KB file, traversal and oversize rejection. Apple network APIs not tested.")
