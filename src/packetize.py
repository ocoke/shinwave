import struct

def packetize_image_date(image_date: bytes, packet_size: int=1024):
    packets = []
    total_packets=(len(image_date) + packet_size - 1) // packet_size
    for i in range(0, len(image_date), packet_size):
        chunk = image_date[i:i+packet_size]
        packet_num = i // packet_size
        header = struct.pack('>IIII', packet_num, total_packets, len(chunk), len(image_date))
        packet = header + chunk
        packets.append(packet)
    return packets # type:list[bytes] btw (I didn't wanna write an arrow bc too much work)! 

def depacketize_image_date(packets: list[bytes]):
    if not packets:
        return b''
    sorted_packets = sorted(packets, key=lambda x: struct.unpack('>I', x[:4])[0])
    _, _, _, total_size = struct.unpack('>IIII', sorted_packets[0][:16])
    reconstructed_date = b''
    for packet in sorted_packets:
        chunk_data = packet[16:]
        reconstructed_date += chunk_data
    return reconstructed_date #type:bytes


