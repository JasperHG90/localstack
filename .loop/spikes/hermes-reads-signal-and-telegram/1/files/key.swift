import Foundation
import Security
SecKeychainSetUserInteractionAllowed(false)
let query: [CFString: Any] = [kSecClass: kSecClassGenericPassword, kSecAttrService: "Signal Safe Storage", kSecReturnData: true]
var found: CFTypeRef?
let status = SecItemCopyMatching(query as CFDictionary, &found)
print("status", status, SecCopyErrorMessageString(status, nil) ?? "" as CFString)
