"""
The sender code for an image
"""

# %%
# ruff: noqa: F405
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from IPython import get_ipython
from PIL import Image
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from comms_lib.pluto import Pluto
from comms_lib.system import DigitalCommSystem

import os, sys
import struct
import time

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../"))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image, decode_image_data
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data, depacketize_image_data
from src.comm.create_message import create_message
from src.comm.read_message import read_message
from src.comm.receive_image_packet import receive_message_packet


INPUT_IMG = "../assets/myfavalbum.jpg" 
OUTPUT_IMG = "../assets/.output.jpg.tmp"
RECONSTRUCTED_IMG = "../assets/reconstructed_image.tmp.jpg"

HEADER_FMT = '>IIII'
HEADER_SIZE = struct.calcsize(HEADER_FMT)


from comms_lib.dsp import (
    get_qam_constellation,
    qam_mapper,
)

# from comms_lib.qam import qam_modulator as qam_mapper
# from comms_lib.qam import qam_demodulator as qam_demapper
from comms_lib.pluto import Pluto
from comms_lib.system3 import DigitalTransmitter, SystemConfiguration

if get_ipython() is not None:
    get_ipython().run_line_magic("reload_ext", "autoreload")
    get_ipython().run_line_magic("autoreload", "2")

os.chdir(Path(__file__).parent)

# ---------------------------------------------------------------
# Digital communication system parameters.
# ---------------------------------------------------------------
fs = 5e6  # baseband sampling rate (samples per second)
sps = 1

# ---------------------------------------------------------------
# Create shared system configuration
# ---------------------------------------------------------------
modulation_order = 16  # 4, 16, 64, 256, etc.
# Size of the image to transmit, need to be the same for both TX and RX




config = SystemConfiguration(
    modulation_order=modulation_order,
    n_pilot_syms=1500,
    seed=123456,
    carrier_frequency=2.45e9,  # 2.45 GHz
    rx_buffer_size=int(.3e6),
    sps=6,
    sample_rate=.6e6,
)


config.save_to_file(Path(__file__).parent / "system_config.json")

# ---------------------------------------------------------------
# Initialize separate transmitter and receiver with SDR devices
# ---------------------------------------------------------------
tx_sdr = Pluto("usb:1.3.5")  # change to your Pluto device
# Create transmitter and receiver with shared configuration
tx = DigitalTransmitter(config, tx_sdr)
# Set gains
tx.set_gain(100)


# transmitter.sdr.tx_hardwaregain_chan0 = 0

# ---------------------------------------------------------------
# Prepare data to transmit
# ---------------------------------------------------------------
# Digital modulation parameters

def main():
    time_start = time.time()
    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=75)

    img_data = read_image_compressed(OUTPUT_IMG)
    packets = packetize_image_data(img_data, packet_size=1000)

    constellation = get_qam_constellation(modulation_order, Es=1)

    for i, packet in enumerate(packets):
        print(f"Transmitting packet {i+1}/{len(packets)}")
        # Create message with FEC and modulation
        rs_img_data = apply_fec_to_image(packet)
        symbols, padding, original_bit_len = digital_modulation(rs_img_data, M=16)

        transmit_signal = create_message(symbols, padding, M=16, sps=sps)

        print("Transmitting signal...")
        tx.transmit_signal(transmit_signal)

        time.sleep(0.1)





    # export configuration to for receiver
    tx.config.save_to_file(Path(__file__).parent / "tx_config.json")
    print("Transmitter configuration saved to tx_config.json")

    print("\nTransmitter configuration:")
    print(f"  Sample rate: {tx.config.sample_rate/1e6:.1f} MHz")
    print(f"  Samples per symbol: {tx.config.sps}")
    print(f"  Carrier frequency: {tx.config.carrier_frequency/1e6:.0f} MHz")
    print(f"  TX gain: {tx.config.tx_gain}")

if __name__ == "__main__":
    main()