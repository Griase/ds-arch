// SPDX-License-Identifier: GPL-2.0
/*
 * Anbernic RG DS Plus control block ("anbernic,misc").
 *
 * Our own implementation, written from the device-tree node and from watching
 * what the vendor kernel exposes. It keeps the same sysfs class and attribute
 * names (under /sys/class/anbernic_misc) so the stock DS menu and our own tools
 * keep working, and does only what the board really needs:
 *   - three status LEDs (work, low power, charge) driven from the battery gauge
 *   - the hall switch state
 *   - the haptic motor on a PWM
 *   - a few plain numbers other programs read and write (tpctrl, lcdswap, ...)
 *
 * The vendor touch driver used to drop touches while tpctrl was 1. The public
 * gt9xx driver has no such check, so here tpctrl is only a stored number.
 */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/kernel.h>
#include <linux/math64.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/pwm.h>
#include <linux/clk.h>
#include <linux/init.h>
#include <linux/io.h>
#include <linux/of_address.h>
#include <linux/printk.h>
#include <linux/sched/debug.h>
#include <linux/timer.h>
#include <linux/workqueue.h>

#define ANB_POLL_MS	2000
#define ANB_LOW_CAP	15	/* percent: low-power LED */

static struct anb {
	struct device *dev;
	struct device_node *np;
	struct gpio_desc *work_led, *lowpwr_led, *charge_led, *hall;
	struct pwm_device *haptic;
	struct delayed_work poll;
	struct mutex lock;
	bool ready;
	/* plain numbers shared with user space */
	int tpctrl, lcdoff, lcdswap, chrg_dev, nds_esckey, nds_pwrkey;
	int openbor_volume, shutdown_cap, shutdown_voltage;
	int brightness, runapp, moto, led_test, work_led_on, lowpwr_led_on;
} A = {
	.chrg_dev = 1, .openbor_volume = 10, .shutdown_cap = 10,
	.shutdown_voltage = 3560, .brightness = 3, .work_led_on = 1,
};

static int parse(const char *buf, long *v)
{
	return kstrtol(buf, 0, v);
}

/* ---- numbers that are only stored --------------------------------------- */
#define NUM_ATTR(_name, _field)						\
static ssize_t _name##_show(struct class *c, struct class_attribute *a,	\
			    char *buf)					\
{ return sprintf(buf, "%d\n", A._field); }				\
static ssize_t _name##_store(struct class *c, struct class_attribute *a,\
			     const char *buf, size_t n)			\
{ long v; if (parse(buf, &v)) return -EINVAL; A._field = v; return n; }\
static CLASS_ATTR_RW(_name)

NUM_ATTR(tpctrl, tpctrl);
NUM_ATTR(nds_esckey, nds_esckey);
NUM_ATTR(nds_pwrkey, nds_pwrkey);
NUM_ATTR(brightness, brightness);
NUM_ATTR(runapp, runapp);

static ssize_t lcdswap_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.lcdswap); }
static ssize_t lcdswap_store(struct class *c, struct class_attribute *a,
			     const char *buf, size_t n)
{ long v; if (parse(buf, &v)) return -EINVAL; A.lcdswap = !!v; return n; }
static CLASS_ATTR_RW(lcdswap);

static ssize_t lcdoff_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.lcdoff); }
static ssize_t lcdoff_store(struct class *c, struct class_attribute *a,
			    const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v))
		return -EINVAL;
	A.lcdoff = v > 1 ? 2 : (v == 1 ? 1 : 0);
	return n;
}
static CLASS_ATTR_RW(lcdoff);

static ssize_t chrg_dev_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.chrg_dev); }
static ssize_t chrg_dev_store(struct class *c, struct class_attribute *a,
			      const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v) || v < 0 || v > 1)
		return -EINVAL;
	A.chrg_dev = v;		/* which gauge the LEDs follow */
	return n;
}
static CLASS_ATTR_RW(chrg_dev);

static ssize_t openbor_volume_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.openbor_volume); }
static ssize_t openbor_volume_store(struct class *c, struct class_attribute *a,
				    const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v))
		return -EINVAL;
	A.openbor_volume = clamp_val(v, 0, 100);
	return n;
}
static CLASS_ATTR_RW(openbor_volume);

static ssize_t shutdown_cap_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.shutdown_cap); }
static ssize_t shutdown_cap_store(struct class *c, struct class_attribute *a,
				  const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v) || v < 0 || v > 100)
		return -EINVAL;
	A.shutdown_cap = v;
	return n;
}
static CLASS_ATTR_RW(shutdown_cap);

static ssize_t shutdown_voltage_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.shutdown_voltage); }
static ssize_t shutdown_voltage_store(struct class *c, struct class_attribute *a,
				      const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v) || v < 3000 || v > 4300)
		return -EINVAL;
	A.shutdown_voltage = v;
	return n;
}
static CLASS_ATTR_RW(shutdown_voltage);

/* ---- read-only facts of this board -------------------------------------- */
static ssize_t boot_device_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "1\n"); }
static CLASS_ATTR_RO(boot_device);

static ssize_t boot_mode_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "0\n"); }
static CLASS_ATTR_RO(boot_mode);

static ssize_t card_num_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "2\n"); }
static CLASS_ATTR_RO(card_num);

static ssize_t spk_state_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "0\n"); }	/* the speaker amp state is not reported */
static CLASS_ATTR_RO(spk_state);

/* The hall switch: 3 when its pin reads 0, otherwise 2 (as the vendor kernel). */
static ssize_t hallkey_show(struct class *c, struct class_attribute *a, char *buf)
{
	int v = A.hall ? gpiod_get_value_cansleep(A.hall) : 1;

	return sprintf(buf, "%u\n", (v == 0) ? 3 : 2);
}
static CLASS_ATTR_RO(hallkey);

/* ---- LEDs --------------------------------------------------------------- */
static void led_set(struct gpio_desc *d, int on)
{
	if (d)
		gpiod_set_value_cansleep(d, !!on);
}

static ssize_t work_led_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.work_led_on); }
static ssize_t work_led_store(struct class *c, struct class_attribute *a,
			      const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v))
		return -EINVAL;
	A.work_led_on = !!v;
	led_set(A.work_led, A.work_led_on);
	return n;
}
static CLASS_ATTR_RW(work_led);

static ssize_t lowpwr_led_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.lowpwr_led_on); }
static ssize_t lowpwr_led_store(struct class *c, struct class_attribute *a,
				const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v))
		return -EINVAL;
	A.lowpwr_led_on = !!v;
	led_set(A.lowpwr_led, A.lowpwr_led_on);
	return n;
}
static CLASS_ATTR_RW(lowpwr_led);

/* 1 = all three LEDs on for a look, 0 = back to automatic. */
static ssize_t led_test_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.led_test); }
static ssize_t led_test_store(struct class *c, struct class_attribute *a,
			      const char *buf, size_t n)
{
	long v;

	if (parse(buf, &v))
		return -EINVAL;
	A.led_test = !!v;
	if (A.led_test) {
		led_set(A.work_led, 1);
		led_set(A.lowpwr_led, 1);
		led_set(A.charge_led, 1);
	}
	return n;
}
static CLASS_ATTR_RW(led_test);

/* ---- haptic motor: 0 = off, 1..100 = strength in percent ---------------- */
static ssize_t moto_show(struct class *c, struct class_attribute *a, char *buf)
{ return sprintf(buf, "%d\n", A.moto); }
static ssize_t moto_store(struct class *c, struct class_attribute *a,
			  const char *buf, size_t n)
{
	struct pwm_state st;
	long v;

	if (parse(buf, &v) || v < 0)
		return -EINVAL;
	if (!A.haptic)
		return -ENODEV;
	v = min_t(long, v, 100);
	pwm_init_state(A.haptic, &st);
	st.duty_cycle = div_u64((u64)st.period * v, 100);
	st.enabled = v > 0;
	if (pwm_apply_state(A.haptic, &st))
		return -EIO;
	A.moto = v;
	return n;
}
static CLASS_ATTR_RW(moto);

static struct attribute *anb_attrs[] = {
	&class_attr_tpctrl.attr, &class_attr_nds_esckey.attr,
	&class_attr_nds_pwrkey.attr, &class_attr_brightness.attr,
	&class_attr_runapp.attr, &class_attr_lcdswap.attr,
	&class_attr_lcdoff.attr, &class_attr_chrg_dev.attr,
	&class_attr_openbor_volume.attr, &class_attr_shutdown_cap.attr,
	&class_attr_shutdown_voltage.attr, &class_attr_boot_device.attr,
	&class_attr_boot_mode.attr, &class_attr_card_num.attr,
	&class_attr_spk_state.attr, &class_attr_hallkey.attr,
	&class_attr_work_led.attr, &class_attr_lowpwr_led.attr,
	&class_attr_led_test.attr, &class_attr_moto.attr,
	NULL,
};
ATTRIBUTE_GROUPS(anb);

static struct class anb_class = {
	.name = "anbernic_misc",
	.owner = THIS_MODULE,
	.class_groups = anb_groups,
};

/* ---- battery driven LEDs ------------------------------------------------ */
static int ps_int(struct power_supply *ps, enum power_supply_property p, int def)
{
	union power_supply_propval v;

	if (ps && !power_supply_get_property(ps, p, &v))
		return v.intval;
	return def;
}

static void anb_poll(struct work_struct *w)
{
	struct power_supply *usb, *gauge;
	int online = 0, status = POWER_SUPPLY_STATUS_UNKNOWN, cap = -1;

	if (!A.led_test) {
		usb = power_supply_get_by_phandle(A.np, "det_usb_supply");
		gauge = power_supply_get_by_phandle(A.np, A.chrg_dev ? "det_gauge1_supply"
								       : "det_gauge0_supply");
		online = ps_int(usb, POWER_SUPPLY_PROP_ONLINE, 0);
		status = ps_int(gauge, POWER_SUPPLY_PROP_STATUS, status);
		cap = ps_int(gauge, POWER_SUPPLY_PROP_CAPACITY, -1);
		if (usb)
			power_supply_put(usb);
		if (gauge)
			power_supply_put(gauge);

		led_set(A.work_led, A.work_led_on);
		led_set(A.charge_led, online && (status == POWER_SUPPLY_STATUS_CHARGING ||
						 status == POWER_SUPPLY_STATUS_FULL));
		led_set(A.lowpwr_led, A.lowpwr_led_on ||
				      (!online && cap >= 0 && cap <= ANB_LOW_CAP));
	}
	schedule_delayed_work(&A.poll, msecs_to_jiffies(ANB_POLL_MS));
}

static void anb_leds_off(void)
{
	led_set(A.work_led, 0);
	led_set(A.lowpwr_led, 0);
	led_set(A.charge_led, 0);
}

static int anb_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	int ret;

	if (A.ready)
		return -EBUSY;
	A.dev = dev;
	A.np = dev->of_node;
	mutex_init(&A.lock);

	A.work_led = devm_gpiod_get_optional(dev, "work-led", GPIOD_OUT_HIGH);
	A.lowpwr_led = devm_gpiod_get_optional(dev, "lowpwr-led", GPIOD_OUT_LOW);
	A.charge_led = devm_gpiod_get_optional(dev, "charge-led", GPIOD_OUT_LOW);
	if (IS_ERR(A.work_led) || IS_ERR(A.lowpwr_led) || IS_ERR(A.charge_led))
		return dev_err_probe(dev, -EINVAL, "LED gpios\n");

	/* the vendor property is called "hall_key", not "hall-gpios" */
	A.hall = gpiod_get_from_of_node(A.np, "hall_key", 0, GPIOD_IN, "hall switch");
	if (IS_ERR(A.hall)) {
		dev_warn(dev, "no hall switch (%ld)\n", PTR_ERR(A.hall));
		A.hall = NULL;
	}

	A.haptic = devm_pwm_get(dev, NULL);
	if (IS_ERR(A.haptic)) {
		dev_info(dev, "no haptic pwm (%ld)\n", PTR_ERR(A.haptic));
		A.haptic = NULL;
	}

	ret = class_register(&anb_class);
	if (ret)
		return ret;

	INIT_DELAYED_WORK(&A.poll, anb_poll);
	schedule_delayed_work(&A.poll, msecs_to_jiffies(500));
	A.ready = true;
	dev_info(dev, "Anbernic misc controls ready (LEDs, hall, haptic)\n");
	return 0;
}

static int anb_remove(struct platform_device *pdev)
{
	cancel_delayed_work_sync(&A.poll);
	anb_leds_off();
	class_unregister(&anb_class);
	if (A.hall)
		gpiod_put(A.hall);
	A.ready = false;
	return 0;
}

static void anb_shutdown(struct platform_device *pdev)
{
	cancel_delayed_work_sync(&A.poll);
	anb_leds_off();
}

static int __maybe_unused anb_suspend(struct device *dev)
{
	cancel_delayed_work_sync(&A.poll);
	anb_leds_off();
	return 0;
}

static int __maybe_unused anb_resume(struct device *dev)
{
	schedule_delayed_work(&A.poll, msecs_to_jiffies(200));
	return 0;
}

static SIMPLE_DEV_PM_OPS(anb_pm, anb_suspend, anb_resume);

static const struct of_device_id anb_of_match[] = {
	{ .compatible = "anbernic,misc" },
	{ }
};
MODULE_DEVICE_TABLE(of, anb_of_match);

/*
 * Boot guard (test-kernel aid, harmless on a healthy boot).
 *
 * The DS has no serial port we can reach, so a kernel that stops early leaves
 * no trace. This makes it leave one:
 *   1. console_loglevel is raised first thing, so the pstore (ramoops) console
 *      records the whole boot, not just warnings.
 *   2. A timer on CPU 1 fires DSBG_SECS after start. If init has not been
 *      reached by then it prints every task's stack and panics. The panic is
 *      saved to ramoops and the machine restarts (CONFIG_PANIC_TIMEOUT), and
 *      since the one-shot recovery request is spent, it comes back on the
 *      stock kernel. /sys/fs/pstore then holds the log.
 *   3. The hardware watchdog is started late in boot (dw_wdt keeps kicking it
 *      once its driver is up), so a hang after that point resets the board too.
 */
#define DSBG_SECS	45
#define DSBG_WDT_SECS	60

static struct timer_list dsbg_timer;

static void dsbg_fire(struct timer_list *t)
{
	if (system_state >= SYSTEM_RUNNING) {
		pr_info("ds boot guard: init reached, timer off\n");
		return;
	}
	pr_err("ds boot guard: init NOT reached after %d s, dumping tasks\n",
	       DSBG_SECS);
	show_state_filter(0);
	panic("ds boot guard: init not reached after %d s", DSBG_SECS);
}

static int __init dsbg_early(void)
{
	console_loglevel = CONSOLE_LOGLEVEL_DEBUG;
	timer_setup(&dsbg_timer, dsbg_fire, 0);
	dsbg_timer.expires = jiffies + DSBG_SECS * HZ;
	add_timer_on(&dsbg_timer, cpu_online(1) ? 1 : 0);
	pr_info("ds boot guard: armed, %d s, loglevel raised\n", DSBG_SECS);
	return 0;
}
early_initcall(dsbg_early);

static int __init dsbg_wdt(void)
{
	struct device_node *np = of_find_compatible_node(NULL, NULL, "snps,dw-wdt");
	struct clk *tclk, *pclk;
	void __iomem *base;
	unsigned long rate = 24000000;
	u64 cycles;
	u32 top = 0, cr;

	if (!np)
		return 0;
	pclk = of_clk_get_by_name(np, "pclk");
	tclk = of_clk_get_by_name(np, "tclk");
	if (IS_ERR(pclk) || IS_ERR(tclk)) {
		pr_warn("ds boot guard: wdt clocks not found, no hardware guard\n");
		return 0;
	}
	if (clk_prepare_enable(pclk) || clk_prepare_enable(tclk)) {
		pr_warn("ds boot guard: wdt clocks would not start\n");
		return 0;
	}
	if (clk_get_rate(tclk))
		rate = clk_get_rate(tclk);
	base = of_iomap(np, 0);
	if (!base)
		return 0;

	cycles = (u64)rate * DSBG_WDT_SECS;
	while (top < 15 && (1ULL << (16 + top)) < cycles)
		top++;
	writel(top | (top << 4), base + 0x04);	/* TORR */
	writel(0x76, base + 0x0c);		/* CRR: kick */
	cr = readl(base);
	writel(cr | 1, base);			/* CR: enable, reset mode */
	writel(0x76, base + 0x0c);
	pr_info("ds boot guard: hardware watchdog on, top=%u rate=%lu (~%llu s)\n",
		top, rate, div64_u64(1ULL << (16 + top), rate));
	return 0;
}
late_initcall(dsbg_wdt);

static struct platform_driver anb_driver = {
	.probe = anb_probe,
	.remove = anb_remove,
	.shutdown = anb_shutdown,
	.driver = {
		.name = "anbernic-misc",
		.of_match_table = anb_of_match,
		.pm = &anb_pm,
	},
};
module_platform_driver(anb_driver);

MODULE_DESCRIPTION("Anbernic RG DS Plus control block");
MODULE_LICENSE("GPL");
