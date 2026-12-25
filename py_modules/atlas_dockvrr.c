// SPDX-License-Identifier: GPL-2.0
/*
 * Lets Intel's graphics driver use VRR through one DisplayPort to HDMI converter.
 *
 * The driver says no for every converter (intel_vrr_is_capable). This changes that answer, for one screen on one
 * connection. Any other screen there keeps the driver's own answer. It also sends the two messages that AMD's driver sends to such a converter, with
 * the driver's own function: Adaptive Sync version 1 for the converter, and FreeSync version 1 for the screen.
 * Gone after a restart.
 */
#include <linux/build_bug.h>
#include <linux/kprobes.h>
#include <linux/module.h>
#include <linux/uaccess.h>
#include <asm/ibt.h>
#include <drm/drm_connector.h>
#include <drm/drm_mode_object.h>
#include <drm/drm_property.h>

/* Where the driver on this kernel was seen to read these. Another layout must not even build. */
static_assert(offsetof(struct drm_connector, dev) == 0x0);
static_assert(offsetof(struct drm_connector, connector_type) == 0x84);
static_assert(offsetof(struct drm_connector, display_info.monitor_range.min_vfreq) == 0x16e);
static_assert(offsetof(struct drm_connector, display_info.monitor_range.max_vfreq) == 0x170);
static_assert(offsetof(struct drm_connector, edid_blob_ptr) == 0x1c0);
static_assert(offsetof(struct drm_property_blob, length) == 0x48);
static_assert(offsetof(struct drm_property_blob, data) == 0x50);
static_assert(offsetof(struct drm_connector_state, connector) == 0x0);
static_assert(offsetof(struct drm_connector_state, hdr_output_metadata) == 0x98);

#define ADAPTIVE 0x22	/* the driver's number for this message, and its place in the list of messages in use */
#define ADAPTIVE_BIT BIT(3)
#define SPARE 0x0a	/* a place for any message; the driver uses it for HDR and "normal colours" */
#define SPARE_BIT BIT(1)
#define SIZE 36

static char *connector = "";
module_param(connector, charp, 0444);
static ushort lowest, highest;
module_param(lowest, ushort, 0444);
module_param(highest, ushort, 0444);
static unsigned long long screen;
module_param(screen, ullong, 0444);
MODULE_PARM_DESC(screen, "Maker, model and serial number: bytes 8 to 15 of the screen's EDID");
static uint used;
module_param(used, uint, 0444);
MODULE_PARM_DESC(used, "How often the answer was changed");

static uint send = 3;
module_param(send, uint, 0444);
MODULE_PARM_DESC(send, "1: Adaptive Sync message, 2: FreeSync message, 3: both");
static uint sent;
module_param(sent, uint, 0444);

static u8 adaptive[SIZE] __aligned(4) = { 0x00, 0x22, 0x01, 0x00 };
/* header, version, length, AMD's number, "supported, enabled, active", lowest and highest rate */
static u8 freesync[SIZE] __aligned(4) = { 0x00, 0x83, 0x1d, 0x13 << 2, 0x01, 0x08, 0x1a, 0, 0, 0, 0, 0x07 };

static void (*write_message)(void *encoder, const void *crtc_state, unsigned int type, const void *frame, ssize_t len);
static void *our_encoder;
static u32 our_bits;

static bool ours(const struct drm_connector *c)
{
	struct drm_property_blob *edid;
	size_t length;
	void *data;
	u64 id;

	if (!c || c->connector_type != DRM_MODE_CONNECTOR_DisplayPort || !c->name || strcmp(c->name, connector) ||
	    !c->display_info.is_hdmi)
		return false;
	/* It may be replaced right now, so a read that fails must only mean "no" */
	if (get_kernel_nofault(edid, &c->edid_blob_ptr) || !edid || get_kernel_nofault(length, &edid->length) ||
	    length < 128 || get_kernel_nofault(data, &edid->data) || get_kernel_nofault(id, (u64 *)((u8 *)data + 8)))
		return false;
	return id == screen;
}

static uint slot;
module_param(slot, uint, 0444);
MODULE_PARM_DESC(slot, "Where the FreeSync message went: 0 nowhere, 1 free place, 2 instead of normal colours, 3 not sent because of HDR");

/* Is this HDR, and not just "normal colours"? */
static bool hdr(const struct drm_property_blob *blob)
{
	const struct hdr_output_metadata *data = blob->data;

	return blob->length < sizeof(*data) || data->hdmi_metadata_type1.eotf;
}

static int asked(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	*(struct drm_connector **)ri->data = (struct drm_connector *)regs->di;
	return 0;
}

static int answered(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	struct drm_connector *c = *(struct drm_connector **)ri->data;

	if ((regs->ax & 0xff) || !ours(c))
		return 0;
	c->display_info.monitor_range.min_vfreq = lowest;
	c->display_info.monitor_range.max_vfreq = highest;
	regs->ax = 1;
	if (!used++)
		pr_info("%s may use VRR, %u-%u Hz\n", connector, lowest, highest);
	return 0;
}

static struct kretprobe probe = {
	.kp.symbol_name = "xe:intel_vrr_is_capable",
	.entry_handler = asked,
	.handler = answered,
	.data_size = sizeof(struct drm_connector *),
	.maxactive = 32,
};

/* intel_dp_set_infoframes(encoder, enable, crtc_state, conn_state): the driver first clears every message */
struct setting { void *encoder; const void *crtc_state; const struct drm_connector_state *conn; bool enable; };

static int setting(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	struct setting *s = (struct setting *)ri->data;

	s->encoder = (void *)regs->di;
	s->enable = regs->si & 0xff;
	s->crtc_state = (const void *)regs->dx;
	s->conn = (const struct drm_connector_state *)regs->cx;
	return 0;
}

static int was_set(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	struct setting *s = (struct setting *)ri->data;
	u32 bits = 0;

	if (!s->enable) {
		if (s->encoder == READ_ONCE(our_encoder))
			WRITE_ONCE(our_bits, 0);
		return 0;
	}
	if (!s->conn || !ours(s->conn->connector))
		return 0;
	if (send & 1) {
		write_message(s->encoder, s->crtc_state, ADAPTIVE, adaptive, SIZE);
		bits |= ADAPTIVE_BIT;
	}
	slot = 0;
	if (send & 2) {
		const struct drm_property_blob *colours = s->conn->hdr_output_metadata;

		if (colours && hdr(colours)) {
			slot = 3;	/* HDR needs the only place that is big enough */
		} else {
			write_message(s->encoder, s->crtc_state, SPARE, freesync, SIZE);
			if (!colours)
				bits |= SPARE_BIT;	/* otherwise the driver planned to use this place */
			slot = colours ? 2 : 1;
		}
	}
	WRITE_ONCE(our_encoder, s->encoder);
	WRITE_ONCE(our_bits, bits);
	if (!sent++)
		pr_info("sent the messages\n");
	pr_info("FreeSync message: place %u\n", slot);
	return 0;
}

/* The driver compares what it sends with what it planned. Ours are left out, or it would complain. */
static int counting(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	*(void **)ri->data = (void *)regs->di;
	return 0;
}

static int counted(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	void *encoder = *(void **)ri->data;

	if (encoder && encoder == READ_ONCE(our_encoder))
		regs->ax &= ~(unsigned long)READ_ONCE(our_bits);
	return 0;
}

static struct kretprobe set_probe = {
	.kp.symbol_name = "xe:intel_dp_set_infoframes",
	.entry_handler = setting,
	.handler = was_set,
	.data_size = sizeof(struct setting),
	.maxactive = 32,
};

static struct kretprobe count_probe = {
	.kp.symbol_name = "xe:intel_hdmi_infoframes_enabled",
	.entry_handler = counting,
	.handler = counted,
	.data_size = sizeof(void *),
	.maxactive = 32,
};

static struct kretprobe *probes[] = { &set_probe, &count_probe, &probe };

static int nothing(struct kprobe *p, struct pt_regs *regs)
{
	return 0;
}

static bool marked(const u8 *at)
{
	u32 code;

	return !get_kernel_nofault(code, (const u32 *)at) && code == gen_endbr();
}

/* Where the driver's send function is. A probe that does nothing finds it; it is taken away again at once. */
static int find_write(void)
{
	struct kprobe k = { .symbol_name = "xe:hsw_write_infoframe", .pre_handler = nothing };
	u8 *at;
	int err = register_kprobe(&k);

	if (err)
		return err;
	at = (u8 *)k.addr;
	unregister_kprobe(&k);
	/* the probe sits behind the mark that a function needs to be called this way */
	if (!marked(at))
		at -= ENDBR_INSN_SIZE;
	if (!marked(at))
		return -ENOEXEC;
	write_message = (void *)at;
	return 0;
}

static int __init start(void)
{
	int err;

	if (!*connector || !screen || lowest < 24 || highest > 240 || highest <= lowest + 10)
		return -EINVAL;
	freesync[12] = lowest;
	freesync[13] = highest;
	err = find_write();
	return err ?: register_kretprobes(probes, ARRAY_SIZE(probes));
}

static void __exit stop(void)
{
	unregister_kretprobes(probes, ARRAY_SIZE(probes));
	pr_info("the answer was changed %u times, %lu missed\n", used, (unsigned long)probe.nmissed);
}

module_init(start);
module_exit(stop);
MODULE_DESCRIPTION("VRR through a DisplayPort to HDMI converter");
MODULE_LICENSE("GPL");
