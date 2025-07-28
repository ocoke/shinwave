import struct

def packetize_image_data(image_data: bytes, packet_size: int=1024):
    packets = []
    total_packets=(len(image_data) + packet_size - 1) // packet_size
    for i in range(0, len(image_data), packet_size):
        chunk = image_data[i:i+packet_size]
        packet_num = i // packet_size
        header = struct.pack('>IIII', packet_num, total_packets, len(chunk), len(image_data))
        packet = header + chunk
        packets.append(packet)
    return packets # type:list[bytes] btw (I didn't wanna write an arrow bc too much work)! 

def depacketize_image_data(packets: list[bytes]):
    if not packets:
        return b''
    sorted_packets = sorted(packets, key=lambda x: struct.unpack('>I', x[:4])[0])
    #unpack header, gpt wrote this line
    _, _, _, total_size = struct.unpack('>IIII', sorted_packets[0][:16])
    reconstructed_data = b''
    #reconstruct image data
    for packet in sorted_packets:
        chunk_data = packet[16:]
        reconstructed_data += chunk_data
    return reconstructed_data #type:bytes

def image_to_packets(image_data: bytes, packet_size: int=1024):
    from .image.compress_jpg import read_image_flatten
    image_bytes = read_image_flatten(image_data)
    packets = packetize_image_data(image_bytes, packet_size)
    return packets

def packets_to_image(packets: list[bytes]):
    from .image.compress_jpg import read_image_flatten
    image_bytes = depacketize_image_data(packets)
    image_data = read_image_flatten(image_bytes)
    return image_data

