import struct
# this is slow :sob: 
def packetize_image_data(image_data: bytes, packet_size: int=1024):
    packets = []
    total_packets=(len(image_data) + packet_size - 1) // packet_size
    for i in range(0, len(image_data), packet_size):
        chunk = image_data[i:i+packet_size]
        original_chunk_size = len(chunk)
        
        # Pad the chunk to packet_size for uniform transmission size
        if len(chunk) < packet_size:
            chunk = chunk + b'\x00' * (packet_size - len(chunk))
        
        packet_num = i // packet_size
        header = struct.pack('>IIII', packet_num, total_packets, original_chunk_size, len(image_data))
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
    # Truncate to the original data size to remove padding
    return reconstructed_data[:total_size] #type:bytes
