import Foundation

struct NearbyPacket: Codable {
    enum Kind: String, Codable { case text, file }
    let kind: Kind
    let name: String
    let body: Data
    static let maxFile = 2 * 1024 * 1024
    static let maxText = 32 * 1024
    enum Invalid: Error { case malformed }
    func validate() throws {
        switch kind {
        case .text:
            guard name.isEmpty, body.count <= Self.maxText, String(data:body,encoding:.utf8) != nil else { throw Invalid.malformed }
        case .file:
            guard !name.isEmpty, name.utf8.count <= 512, body.count <= Self.maxFile, !name.contains("/"), !name.contains("\\"), name != ".", name != ".." else { throw Invalid.malformed }
        }
    }
    func encode() throws -> Data { try validate(); return try JSONEncoder().encode(self) }
    static func decode(_ data: Data) throws -> NearbyPacket {
        guard data.count <= 3 * 1024 * 1024 else { throw Invalid.malformed }
        let value = try JSONDecoder().decode(NearbyPacket.self, from:data); try value.validate(); return value
    }
}
