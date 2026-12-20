import { prepareZXingModule, readBarcodes } from "zxing-wasm/reader"
import wasmUrl from "zxing-wasm/reader/zxing_reader.wasm?url"

prepareZXingModule({ overrides: { locateFile: () => wasmUrl } })

export async function decodeQr(image: ImageData) {
  const [result] = await readBarcodes(image, {
    formats: ["QRCode", "MicroQRCode"],
    maxNumberOfSymbols: 1,
    textMode: "Plain",
  })
  return result?.text
}
