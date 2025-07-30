from src.comm.read_message import read_message
from src.fec import decode_image_data
import struct

HEADER_FMT  = '>IIII'
HEADER_SIZE = struct.calcsize(HEADER_FMT)


def receive_message_packet(packet: bytes, sps: int) -> tuple[bytes, int, int]:
    # Process the received packet
    try:
        fec_encoded = read_message(packet, M=16, sps=sps)
        app_packet_bytes = decode_image_data(fec_encoded)

        if len(app_packet_bytes) < HEADER_SIZE:
            return None, None, None

        # extract the header info for logging
        # in this case, the header is 16 bytes
        header_size = HEADER_SIZE

        header = app_packet_bytes[:header_size]

        # unpack the header
        unpacked_header = struct.unpack(HEADER_FMT, header)
        packet_num, total_packets, chunk_size, total_size = unpacked_header

        print(f"Packet Number: {packet_num}, Total Packets: {total_packets}, Chunk Size: {chunk_size}, Total Size: {total_size}")

        # Validate that the packet header makes sense
        # Packet numbers should be reasonable and chunk size should be positive but not too large
        if packet_num < 0 or packet_num > 100000 or total_packets < 1 or total_packets > 100000 or chunk_size < 0 or chunk_size > 10000:
            print(f"Warning: Invalid packet header detected, skipping packet (num={packet_num}, total={total_packets}, chunk_size={chunk_size})")
            return None, None, None

        # The FEC decoded data contains the original packet with potential padding
        # We need to extract only the valid data based on the header
        # The valid packet size is header_size + chunk_size
        valid_packet_size = header_size + chunk_size
        if valid_packet_size > len(app_packet_bytes):
            print(f"Warning: Packet claims to be larger than available data, skipping packet")
            return None, None, None
            
        original_packet = app_packet_bytes[:valid_packet_size]

        # Return the original packet data without FEC padding
        return original_packet, packet_num, total_packets
        
    except Exception as e:
        print(f"Warning: Failed to decode packet due to error: {e}")
        return None, None, None
    