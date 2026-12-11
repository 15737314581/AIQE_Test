/**
 * MD5 摘要（32 位小写十六进制）
 * 仅用于接口调试的动态签名场景，避免为单个能力引入第三方依赖
 */

// 每轮左移位数
const SHIFTS = [
  7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
  5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
  4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
  6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21
]

// K[i] = floor(abs(sin(i + 1)) * 2^32)
const TABLE = Array.from({ length: 64 }, (_, i) =>
  Math.floor(Math.abs(Math.sin(i + 1)) * 0x100000000) >>> 0
)

/** UTF-8 字节数组（浏览器与 Node 均支持 TextEncoder） */
function toBytes(input) {
  return new TextEncoder().encode(String(input))
}

export function md5(input) {
  const bytes = toBytes(input)
  const length = bytes.length
  // 填充到 length % 64 == 56，末尾 8 字节存原始字节长度（bit）
  const total = ((length + 8) >>> 6 << 6) + 64
  const buffer = new Uint8Array(total)
  buffer.set(bytes)
  buffer[length] = 0x80
  const bitLength = length * 8
  for (let i = 0; i < 4; i += 1) {
    buffer[total - 8 + i] = (bitLength >>> (i * 8)) & 0xff
  }

  let a0 = 0x67452301
  let b0 = 0xefcdab89
  let c0 = 0x98badcfe
  let d0 = 0x10325476

  for (let offset = 0; offset < total; offset += 64) {
    const words = new Uint32Array(16)
    for (let i = 0; i < 16; i += 1) {
      const start = offset + i * 4
      words[i] =
        (buffer[start] |
          (buffer[start + 1] << 8) |
          (buffer[start + 2] << 16) |
          (buffer[start + 3] << 24)) >>> 0
    }

    let a = a0
    let b = b0
    let c = c0
    let d = d0

    for (let i = 0; i < 64; i += 1) {
      let f
      let index
      if (i < 16) {
        f = (b & c) | (~b & d)
        index = i
      } else if (i < 32) {
        f = (d & b) | (~d & c)
        index = (5 * i + 1) % 16
      } else if (i < 48) {
        f = b ^ c ^ d
        index = (3 * i + 5) % 16
      } else {
        f = c ^ (b | ~d)
        index = (7 * i) % 16
      }
      const sum = (a + f + TABLE[i] + words[index]) >>> 0
      const shift = SHIFTS[i]
      a = d
      d = c
      c = b
      b = (b + ((sum << shift) | (sum >>> (32 - shift)))) >>> 0
    }

    a0 = (a0 + a) >>> 0
    b0 = (b0 + b) >>> 0
    c0 = (c0 + c) >>> 0
    d0 = (d0 + d) >>> 0
  }

  const hex = (value) =>
    Array.from({ length: 4 }, (_, i) => ((value >>> (i * 8)) & 0xff).toString(16).padStart(2, '0')).join('')

  return hex(a0) + hex(b0) + hex(c0) + hex(d0)
}
