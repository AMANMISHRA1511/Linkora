import Foundation
import SwiftUI
import MultipeerConnectivity

final class NearbyModel: NSObject, ObservableObject, MCSessionDelegate, MCNearbyServiceBrowserDelegate, MCNearbyServiceAdvertiserDelegate {
    struct Invitation: Identifiable { let id = UUID(); let peer: MCPeerID; let reply: (Bool, MCSession?) -> Void }
    @Published var found: [MCPeerID] = []
    @Published var connected: [MCPeerID] = []
    @Published var invitation: Invitation?
    @Published var events: [String] = []
    @Published var latest: NearbyPacket?
    @Published var active = false
    private let id = MCPeerID(displayName: "Linkora-" + String(UUID().uuidString.prefix(8)))
    private lazy var session: MCSession = { let s = MCSession(peer:id, securityIdentity:nil, encryptionPreference:.required);s.delegate=self;return s }()
    private lazy var browser: MCNearbyServiceBrowser = { let b=MCNearbyServiceBrowser(peer:id, serviceType:"linkora-local");b.delegate=self;return b }()
    private lazy var advertiser: MCNearbyServiceAdvertiser = { let a=MCNearbyServiceAdvertiser(peer:id, discoveryInfo:nil, serviceType:"linkora-local");a.delegate=self;return a }()
    var localName:String { id.displayName }
    func append(_ s:String){ events.append(s); if events.count>150 {events.removeFirst(events.count-150)} }
    func start(){ guard !active else{return};active=true;browser.startBrowsingForPeers();advertiser.startAdvertisingPeer();append("Nearby discovery started") }
    func stop(){ active=false;browser.stopBrowsingForPeers();advertiser.stopAdvertisingPeer();invitation?.reply(false,nil);invitation=nil;session.disconnect();found=[];connected=[];append("Disconnected") }
    func invite(_ peer:MCPeerID){guard active,found.contains(peer),!connected.contains(peer) else{return};browser.invitePeer(peer,to:session,withContext:nil,timeout:30);append("Invitation sent to \(peer.displayName)")}
    func answer(_ invite:Invitation,accept:Bool){guard invitation?.id==invite.id else{return};invitation=nil;invite.reply(accept,accept ? session:nil);append(accept ? "Invitation accepted" : "Invitation declined")}
    func send(_ packet:NearbyPacket){guard !session.connectedPeers.isEmpty else{append("No connected devices");return};do{let encoded=try packet.encode();try session.send(encoded,toPeers:session.connectedPeers,with:.reliable);append(packet.kind == .text ? "You: " + (String(data:packet.body,encoding:.utf8) ?? "") : "Sent file: \(packet.name)")}catch{append("Send failed: \(error.localizedDescription)")}}
    func sendFile(_ url:URL){let scoped=url.startAccessingSecurityScopedResource();defer{if scoped{url.stopAccessingSecurityScopedResource()}};do{let handle=try FileHandle(forReadingFrom:url);defer{try? handle.close()};let bytes=try handle.read(upToCount:NearbyPacket.maxFile+1) ?? Data();guard bytes.count<=NearbyPacket.maxFile else{append("File exceeds 2 MiB");return};send(NearbyPacket(kind:.file,name:url.lastPathComponent,body:bytes))}catch{append("File read failed: \(error.localizedDescription)")}}
    func browser(_ browser:MCNearbyServiceBrowser,foundPeer peerID:MCPeerID,withDiscoveryInfo info:[String:String]?){DispatchQueue.main.async{if self.active && !self.found.contains(peerID){self.found.append(peerID)}}}
    func browser(_ browser:MCNearbyServiceBrowser,lostPeer peerID:MCPeerID){DispatchQueue.main.async{self.found.removeAll{$0==peerID}}}
    func browser(_ browser:MCNearbyServiceBrowser,didNotStartBrowsingForPeers error:Error){DispatchQueue.main.async{self.append("Discovery unavailable: \(error.localizedDescription)")}}
    func advertiser(_ advertiser:MCNearbyServiceAdvertiser,didNotStartAdvertisingPeer error:Error){DispatchQueue.main.async{self.append("Advertising unavailable: \(error.localizedDescription)")}}
    func advertiser(_ advertiser:MCNearbyServiceAdvertiser,didReceiveInvitationFromPeer peerID:MCPeerID,withContext context:Data?,invitationHandler:@escaping (Bool,MCSession?)->Void){DispatchQueue.main.async{guard self.active,self.invitation==nil else{invitationHandler(false,nil);return};let invite=Invitation(peer:peerID,reply:invitationHandler);self.invitation=invite;DispatchQueue.main.asyncAfter(deadline:.now()+25){if self.invitation?.id==invite.id{self.answer(invite,accept:false)}}}}
    func session(_ session:MCSession,peer peerID:MCPeerID,didChange state:MCSessionState){DispatchQueue.main.async{self.connected=session.connectedPeers;self.append("\(peerID.displayName): \(state == .connected ? "connected" : state == .connecting ? "connecting" : "disconnected")")}}
    func session(_ session:MCSession,didReceive data:Data,fromPeer peerID:MCPeerID){DispatchQueue.main.async{guard self.active,self.session.connectedPeers.contains(peerID) else{return};do{let packet=try NearbyPacket.decode(data);if packet.kind == .text{self.append(peerID.displayName+": "+(String(data:packet.body,encoding:.utf8) ?? ""))}else{self.latest=packet;self.append("Received \(packet.name) from \(peerID.displayName)")}}catch{self.append("Malformed or oversized item rejected")}}}
    func session(_ session:MCSession,didReceive stream:InputStream,withName streamName:String,fromPeer peerID:MCPeerID){stream.close()}
    func session(_ session:MCSession,didStartReceivingResourceWithName resourceName:String,fromPeer peerID:MCPeerID,with progress:Progress){progress.cancel()}
    func session(_ session:MCSession,didFinishReceivingResourceWithName resourceName:String,fromPeer peerID:MCPeerID,at localURL:URL?,withError error:Error?){}
}
