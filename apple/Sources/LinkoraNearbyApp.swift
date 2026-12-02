import SwiftUI
import UniformTypeIdentifiers

struct ExportDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.data] }
    var data:Data
    init(data:Data){self.data=data}
    init(configuration: ReadConfiguration)throws{data=configuration.file.regularFileContents ?? Data()}
    func fileWrapper(configuration:WriteConfiguration)throws->FileWrapper{FileWrapper(regularFileWithContents:data)}
}
@main struct LinkoraNearbyApp: App {
    var body:some Scene{WindowGroup{NearbyView()}}
}
struct NearbyView:View{
    @StateObject private var model=NearbyModel()
    @State private var message=""
    @State private var importing=false
    @State private var exporting=false
    @State private var export:ExportDocument?
    var body:some View{
        ScrollView{VStack(alignment:.leading,spacing:16){
            Text("linkora.").font(.system(size:40,weight:.bold)).foregroundStyle(Color.indigo)
            Text("Nearby / offline").font(.title2.bold())
            Text("\(model.localName) · \(model.connected.count) connected").font(.subheadline).foregroundStyle(.secondary)
            Text("Discover nearby Apple devices. Both users must approve the connection. Verify the displayed device name together before connecting. No SIM or internet is needed for a supported local session.").font(.subheadline)
            HStack{Button(model.active ? "Stop & disconnect" : "Start discovery"){if model.active{model.stop()}else{model.start()}}.buttonStyle(.borderedProminent)}
            ForEach(model.found,id:\.self){peer in HStack{Text(peer.displayName);Spacer();Button(model.connected.contains(peer) ? "Connected" : "Invite"){model.invite(peer)}.disabled(model.connected.contains(peer))}}
            Divider();Text("Conversation").font(.headline)
            ForEach(Array(model.events.enumerated()),id:\.offset){_,event in Text(event).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading).padding(8).background(Color.indigo.opacity(0.07),in:RoundedRectangle(cornerRadius:8))}
            TextField("Write a nearby message",text:$message).textFieldStyle(.roundedBorder)
            HStack{Button("Send"){if !message.isEmpty{model.send(NearbyPacket(kind:.text,name:"",body:Data(message.utf8)));message=""}}.buttonStyle(.borderedProminent).disabled(model.connected.isEmpty);Button("Share file"){importing=true}.buttonStyle(.bordered).disabled(model.connected.isEmpty)}
            if let latest=model.latest{Button("Save \(latest.name)"){export=ExportDocument(data:latest.body);exporting=true}.buttonStyle(.bordered)}
            Text("Experimental nearby Apple transport; not synchronized with Linkora web accounts. Maximum file size 2 MiB.").font(.caption).foregroundStyle(.secondary)
        }.padding(24)}
        .sheet(item:$model.invitation,onDismiss:{if let invite=model.invitation{model.answer(invite,accept:false)}}){invite in VStack(spacing:18){Text("Connection request").font(.headline);Text(invite.peer.displayName);Text("Only accept a device you have verified in person.");Button("Accept"){model.answer(invite,accept:true)}.buttonStyle(.borderedProminent);Button("Decline",role:.destructive){model.answer(invite,accept:false)}}.padding(30).interactiveDismissDisabled()}
        .fileImporter(isPresented:$importing,allowedContentTypes:[.data]){result in if case .success(let url)=result{model.sendFile(url)}}
        .fileExporter(isPresented:$exporting,document:export,contentType:.data,defaultFilename:model.latest?.name ?? "file"){result in if case .failure(let error)=result{model.append("Export failed: \(error.localizedDescription)")}}
    }
}
