import Foundation
import CoreBluetooth
let serviceID = CBUUID(string: "9E410000-ABCD-4567-8123-123456789ABC")
let ctlID = CBUUID(string: "9E410001-ABCD-4567-8123-123456789ABC")
let dataID = CBUUID(string: "9E410002-ABCD-4567-8123-123456789ABC")
let resultID = CBUUID(string: "9E410003-ABCD-4567-8123-123456789ABC")
class Receiver: NSObject, CBPeripheralManagerDelegate {
    var manager: CBPeripheralManager!
    var seen = Set<UInt32>()
    var bytes: UInt64 = 0
    var first: TimeInterval? = nil
    var last: TimeInterval = 0
    var token: UInt32? = nil
    var snapshot = Data()
    override init() { super.init(); manager = CBPeripheralManager(delegate: self, queue: nil) }
    func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        guard peripheral.state == .poweredOn else { print("BLE state: \(peripheral.state.rawValue)"); return }
        peripheral.removeAllServices()
        let ctl = CBMutableCharacteristic(type: ctlID, properties: [.write], value: nil, permissions: [.writeable])
        let data = CBMutableCharacteristic(type: dataID, properties: [.writeWithoutResponse], value: nil, permissions: [.writeable])
        let result = CBMutableCharacteristic(type: resultID, properties: [.read], value: nil, permissions: [.readable])
        let service = CBMutableService(type: serviceID, primary: true)
        service.characteristics = [ctl,data,result]; peripheral.add(service)
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, didAdd service: CBService, error: Error?) {
        if let error = error { print(error); return }
        peripheral.startAdvertising([CBAdvertisementDataServiceUUIDsKey:[serviceID], CBAdvertisementDataLocalNameKey:"WirelessLab"])
    }
    func peripheralManagerDidStartAdvertising(_ peripheral: CBPeripheralManager, error: Error?) { print(error.map { "Advertising error: \($0)" } ?? "BLE receiver ready") }
    func u32(_ d: Data, _ offset: Int) -> UInt32 { d.dropFirst(offset).prefix(4).reduce(UInt32(0)) { ($0 << 8) | UInt32($1) } }
    func peripheralManager(_ peripheral: CBPeripheralManager, didReceiveWrite requests: [CBATTRequest]) {
        for r in requests {
            guard let d = r.value else { continue }
            if r.characteristic.uuid == ctlID {
                if d.count == 5 && d.first == 1 { token = u32(d,1); seen.removeAll(); bytes=0; first=nil; last=0; snapshot=Data() }
                peripheral.respond(to:r, withResult:.success)
            } else if r.characteristic.uuid == dataID && d.count > 8 && token == u32(d,0) {
                if seen.insert(u32(d,4)).inserted { let now = ProcessInfo.processInfo.systemUptime; if first == nil { first=now }; last=now; bytes += UInt64(d.count-8) }
            }
        }
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, didReceiveRead request: CBATTRequest) {
        if request.offset == 0 {
            let duration = first.map { last-$0 } ?? 0
            // 20 bytes: token, unique packet count, received bytes, duration ms
            var data = Data()
            for v in [token ?? 0, UInt32(seen.count), UInt32(clamping:bytes), UInt32(clamping:Int64(duration*1000))] { var be = v.bigEndian; withUnsafeBytes(of:&be) { data.append(contentsOf:$0) } }
            snapshot=data
        }
        guard request.offset <= snapshot.count else { peripheral.respond(to:request, withResult:.invalidOffset); return }
        request.value = snapshot.dropFirst(request.offset); peripheral.respond(to:request, withResult:.success)
    }
}
let receiver = Receiver()
RunLoop.main.run()
