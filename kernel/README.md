# DS kernel

Our own build of the Linux kernel for the Anbernic RG DS Plus. It is Rockchip's public 6.1 source built with the
DS's own saved configuration, plus the little that is missing:

* `stock.config`: the config of the 6.1.141 kernel the DS ships with (read from the running DS).
* `ds.fragment`: the only changes on top of it: our `anbernic,misc` driver, kexec (to test kernels without flashing),
  restart 10 seconds after a panic, and no debug tables.
* `drivers/anbernic_misc.c`: the control block (status LEDs, hall switch, haptic motor, the `/sys/class/anbernic_misc`
  flags). It is not in Rockchip's public source, so it is written from the DS's device tree and from how the stock
  kernel behaves. Checking every chip in the device tree against the source showed this is the only driver that was missing.
* `tools/mkfit.py`: swaps the kernel inside the DS's own boot image and fixes its hash. With the stock kernel it
  rebuilds the stock image byte for byte.
* `tools/ds-kernel-test.sh`: runs on the DS. Writes a test image into the recovery partition only (p4), boots it once,
  and can put the original back. The normal boot partition (p3) is never touched. A normal restart or a power cycle
  returns to the stock kernel.

Build: Actions > "DS kernel" > Run workflow. The artifact holds `Image`, `kernel.config`, `modules.tar.gz` and checksums.
Nothing in this folder writes to the DS by itself.

Not done yet: the analog stick (an analog multiplexer read through the SARADC), the Wi-Fi module for our kernel
(the stock Realtek module was built for 6.1.141; the stock config allows forcing it in), the headphone state.
