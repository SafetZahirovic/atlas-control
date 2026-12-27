// SPDX-License-Identifier: GPL-2.0-only OR BSD-3-Clause
/*
 * Fan speed of the Acer Predator Atlas 8 (PA08-I51)
 *
 * The two fans are "system" fans in Acer's gaming WMI interface; acer-wmi only
 * knows CPU and GPU fans, which this firmware rejects.
 *
 * In manual mode the firmware takes a speed as an absolute one only for some
 * seconds after the mode was selected, so the mode is selected again every
 * second. The firmware does not step in when it gets hot. So the fans go back
 * to automatic when nobody sets a speed for a while, on suspend, on shutdown
 * and when the driver is removed.
 *
 * Manual without that adds the last speed to the automatic one. The firmware can
 * be left like this, by another system for example. So manual only counts as such while this driver holds it.
 */
#include <linux/bitfield.h>
#include <linux/bits.h>
#include <linux/cleanup.h>
#include <linux/device.h>
#include <linux/dmi.h>
#include <linux/hwmon.h>
#include <linux/jiffies.h>
#include <linux/math.h>
#include <linux/minmax.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/pm.h>
#include <linux/slab.h>
#include <linux/unaligned.h>
#include <linux/wmi.h>
#include <linux/workqueue.h>

#define ATLAS_GAMING_GUID	"7A4DDFE7-5B5D-40B4-8595-4408E0CC7F56"

#define ATLAS_SET_BEHAVIOR	14
#define ATLAS_GET_BEHAVIOR	15
#define ATLAS_SET_SPEED		16

#define ATLAS_FANS		2
#define ATLAS_AUTO		1
#define ATLAS_MANUAL		3
#define ATLAS_MIN_PERCENT	10	/* below this the fans stop and start again */

#define ATLAS_HOLD		(1 * HZ)
#define ATLAS_WATCHDOG		(10 * HZ)

struct atlas_fan {
	struct wmi_device *wdev;
	struct mutex lock;		/* everything below, and the order of calls */
	struct delayed_work hold;
	unsigned long fed;		/* jiffies of the last speed from user space */
	bool manual[ATLAS_FANS];
	u8 percent[ATLAS_FANS];
};

/* The fans are number 1 and 2 of the firmware's list; the speed counts from 1 */
static u64 atlas_fan_behavior(int fan, u8 behavior)
{
	return ((u64)behavior << (16 + 2 * (fan + 1))) | BIT(fan + 1);
}

static int atlas_fan_call(struct atlas_fan *data, u32 method, const void *in, size_t len, u64 *result)
{
	const struct wmi_buffer input = { .length = len, .data = (void *)in };
	struct wmi_buffer output;
	int ret;

	ret = wmidev_invoke_method(data->wdev, 0, method, &input, &output, sizeof(__le32));
	if (ret)
		return ret;

	if (output.length >= sizeof(__le64))
		*result = get_unaligned_le64(output.data);
	else
		*result = get_unaligned_le32(output.data);
	kfree(output.data);

	/* The low byte is the status */
	return *result & 0xff ? -EIO : 0;
}

static int atlas_fan_set(struct atlas_fan *data, u32 method, u64 value)
{
	__le64 in = cpu_to_le64(value);
	u64 result;

	return atlas_fan_call(data, method, &in, sizeof(in), &result);
}

static int atlas_fan_get_behavior(struct atlas_fan *data, int fan, u8 *behavior)
{
	__le32 in = cpu_to_le32(BIT(fan + 1));
	u64 result;
	int ret;

	ret = atlas_fan_call(data, ATLAS_GET_BEHAVIOR, &in, sizeof(in), &result);
	if (ret)
		return ret;

	*behavior = (result >> (8 + 2 * (fan + 1))) & 3;
	return 0;
}

/* Selects manual again for every fan that is held */
static int atlas_fan_arm(struct atlas_fan *data)
{
	u64 value = 0;
	int fan;

	for (fan = 0; fan < ATLAS_FANS; fan++)
		if (data->manual[fan])
			value |= atlas_fan_behavior(fan, ATLAS_MANUAL);

	return value ? atlas_fan_set(data, ATLAS_SET_BEHAVIOR, value) : 0;
}

/* Both fans at once and tried three times: this is the way back */
static int atlas_fan_release(struct atlas_fan *data)
{
	u64 value = atlas_fan_behavior(0, ATLAS_AUTO) | atlas_fan_behavior(1, ATLAS_AUTO);
	int ret, i;

	lockdep_assert_held(&data->lock);

	for (i = 0; i < 3; i++) {
		ret = atlas_fan_set(data, ATLAS_SET_BEHAVIOR, value);
		if (!ret)
			break;
	}

	data->manual[0] = false;
	data->manual[1] = false;
	if (ret)
		dev_err(&data->wdev->dev, "fans may not be automatic again: %d\n", ret);
	return ret;
}

/* Is a fan manual, held by this driver or left like that by somebody else? */
static bool atlas_fan_any_manual(struct atlas_fan *data)
{
	u8 behavior;
	int fan;

	for (fan = 0; fan < ATLAS_FANS; fan++)
		if (data->manual[fan] ||
		    (!atlas_fan_get_behavior(data, fan, &behavior) && behavior == ATLAS_MANUAL))
			return true;

	return false;
}

static void atlas_fan_hold(struct work_struct *work)
{
	struct atlas_fan *data = container_of(work, struct atlas_fan, hold.work);

	guard(mutex)(&data->lock);

	if (!data->manual[0] && !data->manual[1])
		return;

	if (time_after(jiffies, data->fed + ATLAS_WATCHDOG)) {
		dev_warn(&data->wdev->dev, "no new fan speed for a while, back to automatic\n");
		atlas_fan_release(data);
		return;
	}

	if (atlas_fan_arm(data)) {
		dev_warn(&data->wdev->dev, "could not hold the fan speed, back to automatic\n");
		atlas_fan_release(data);
		return;
	}

	schedule_delayed_work(&data->hold, ATLAS_HOLD);
}

static int atlas_fan_set_percent(struct atlas_fan *data, int fan, u8 percent)
{
	int ret;

	ret = atlas_fan_set(data, ATLAS_SET_SPEED, ((u64)percent << 8) | (fan + 2));
	if (ret)
		return ret;

	data->percent[fan] = percent;
	data->fed = jiffies;
	return 0;
}

static int atlas_fan_set_manual(struct atlas_fan *data, int fan)
{
	int ret;

	data->fed = jiffies;
	if (data->manual[fan])
		return 0;

	data->manual[fan] = true;
	ret = atlas_fan_arm(data);
	if (!ret)
		ret = atlas_fan_set_percent(data, fan, data->percent[fan]);
	if (ret) {
		atlas_fan_release(data);
		return ret;
	}

	mod_delayed_work(system_percpu_wq, &data->hold, ATLAS_HOLD);
	return 0;
}

static int atlas_fan_set_auto(struct atlas_fan *data, int fan)
{
	int ret;

	if (!data->manual[!fan])
		return atlas_fan_release(data);

	ret = atlas_fan_set(data, ATLAS_SET_BEHAVIOR, atlas_fan_behavior(fan, ATLAS_AUTO));
	if (ret)
		return atlas_fan_release(data);

	data->manual[fan] = false;
	return 0;
}

static umode_t atlas_fan_visible(const void *drvdata, enum hwmon_sensor_types type, u32 attr, int channel)
{
	return 0644;
}

static int atlas_fan_read(struct device *dev, enum hwmon_sensor_types type, u32 attr, int channel, long *val)
{
	struct atlas_fan *data = dev_get_drvdata(dev);
	u8 behavior;
	int ret;

	guard(mutex)(&data->lock);

	switch (attr) {
	case hwmon_pwm_input:
		*val = DIV_ROUND_CLOSEST(data->percent[channel] * 255, 100);
		return 0;
	case hwmon_pwm_enable:
		ret = atlas_fan_get_behavior(data, channel, &behavior);
		if (ret)
			return ret;
		if (behavior == ATLAS_MANUAL && data->manual[channel])
			*val = 1;
		else
			*val = behavior == ATLAS_AUTO ? 2 : 0;
		return 0;
	default:
		return -EOPNOTSUPP;
	}
}

static int atlas_fan_write(struct device *dev, enum hwmon_sensor_types type, u32 attr, int channel, long val)
{
	struct atlas_fan *data = dev_get_drvdata(dev);
	u8 percent;

	guard(mutex)(&data->lock);

	switch (attr) {
	case hwmon_pwm_input:
		if (val < 0 || val > 255)
			return -EINVAL;
		percent = max(DIV_ROUND_CLOSEST(val * 100, 255), ATLAS_MIN_PERCENT);
		if (!data->manual[channel]) {
			data->percent[channel] = percent;	/* used when it becomes manual */
			return 0;
		}
		return atlas_fan_set_percent(data, channel, percent);
	case hwmon_pwm_enable:
		if (val == 1)
			return atlas_fan_set_manual(data, channel);
		if (val == 2)
			return atlas_fan_set_auto(data, channel);
		return -EINVAL;
	default:
		return -EOPNOTSUPP;
	}
}

static const struct hwmon_ops atlas_fan_ops = {
	.is_visible = atlas_fan_visible,
	.read = atlas_fan_read,
	.write = atlas_fan_write,
};

static const struct hwmon_channel_info * const atlas_fan_info[] = {
	HWMON_CHANNEL_INFO(pwm, HWMON_PWM_INPUT | HWMON_PWM_ENABLE, HWMON_PWM_INPUT | HWMON_PWM_ENABLE),
	NULL
};

static const struct hwmon_chip_info atlas_fan_chip = {
	.ops = &atlas_fan_ops,
	.info = atlas_fan_info,
};

static void atlas_fan_stop(struct atlas_fan *data)
{
	scoped_guard(mutex, &data->lock)
		if (atlas_fan_any_manual(data))
			atlas_fan_release(data);
	cancel_delayed_work_sync(&data->hold);
}

/* Runs after the hwmon files are gone, so nobody can take the fans again */
static void atlas_fan_unwind(void *data)
{
	atlas_fan_stop(data);
}

static const struct dmi_system_id atlas_fan_dmi[] = {
	{
		.matches = {
			DMI_EXACT_MATCH(DMI_SYS_VENDOR, "Acer"),
			DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "Predator PA08-I51"),
		},
	},
	{ }
};
MODULE_DEVICE_TABLE(dmi, atlas_fan_dmi);

static int atlas_fan_probe(struct wmi_device *wdev, const void *context)
{
	struct device *hwmon;
	struct atlas_fan *data;
	u8 behavior;
	int ret, fan;

	if (!dmi_check_system(atlas_fan_dmi))
		return -ENODEV;

	data = devm_kzalloc(&wdev->dev, sizeof(*data), GFP_KERNEL);
	if (!data)
		return -ENOMEM;

	data->wdev = wdev;
	ret = devm_mutex_init(&wdev->dev, &data->lock);
	if (ret)
		return ret;
	INIT_DELAYED_WORK(&data->hold, atlas_fan_hold);
	dev_set_drvdata(&wdev->dev, data);

	/* Only looks: a firmware that does not know these fans is left alone */
	for (fan = 0; fan < ATLAS_FANS; fan++) {
		ret = atlas_fan_get_behavior(data, fan, &behavior);
		if (ret)
			return dev_err_probe(&wdev->dev, ret, "fan %d does not answer\n", fan + 1);
		data->percent[fan] = 60;
	}

	ret = devm_add_action_or_reset(&wdev->dev, atlas_fan_unwind, data);
	if (ret)
		return ret;

	scoped_guard(mutex, &data->lock)
		if (atlas_fan_any_manual(data)) {
			dev_info(&wdev->dev, "the fans were left on manual, back to automatic\n");
			atlas_fan_release(data);
		}

	hwmon = devm_hwmon_device_register_with_info(&wdev->dev, "atlas_fan", data, &atlas_fan_chip, NULL);
	return PTR_ERR_OR_ZERO(hwmon);
}

static void atlas_fan_shutdown(struct wmi_device *wdev)
{
	atlas_fan_stop(dev_get_drvdata(&wdev->dev));
}

static int atlas_fan_suspend(struct device *dev)
{
	atlas_fan_stop(dev_get_drvdata(dev));
	return 0;
}

/* After waking the fans stay automatic until somebody takes them again */
static DEFINE_SIMPLE_DEV_PM_OPS(atlas_fan_pm, atlas_fan_suspend, NULL);

static const struct wmi_device_id atlas_fan_ids[] = {
	{ .guid_string = ATLAS_GAMING_GUID },
	{ }
};

static struct wmi_driver atlas_fan_driver = {
	.driver = {
		.name = "atlas_fan",
		.pm = pm_sleep_ptr(&atlas_fan_pm),
	},
	.id_table = atlas_fan_ids,
	.probe = atlas_fan_probe,
	.shutdown = atlas_fan_shutdown,
};
module_wmi_driver(atlas_fan_driver);

MODULE_DESCRIPTION("Fan speed of the Acer Predator Atlas 8");
MODULE_LICENSE("Dual BSD/GPL");
