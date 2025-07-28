# ShinWave

## Test on JPEG Image

### Sender Side

1. Load the JPEG image into a single byte array.

2. Divide the byte array into small, fixed-size packets. At the beginning of each packet, add a header containing a unique, sequential number.

3. Encrypt the payload of each individual packet using a symmetric cipher like AES.

4. Process each encrypted packet with Reed-Solomon code for error correction.

5. Convert the final bits of each packet into a radio signal using a modulation scheme and send it via the SDR.