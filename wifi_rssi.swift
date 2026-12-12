import CoreWLAN
print(CWWiFiClient.shared().interface()?.rssiValue() ?? 0)
