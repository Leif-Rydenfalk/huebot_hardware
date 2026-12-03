/* Execute unmodified upstream firmware with its own host-test fake SPI. */
#define main upstream_test_main
#include "scrapmeta/imu_to_dxl/firmware/tests/test_host.c"
#undef main

static int fail_gyro;
static int32_t probe_read(void *user, uint8_t reg, uint8_t *data, uint16_t len)
{
    if (fail_gyro && reg == 0x22u) return -1;
    return fake_imu_read(user, reg, data, len);
}

static void report(const char *kind, unsigned index, md_lsm6_t *d, int ok)
{
    md_control_table_t table;
    md_control_table_init(&table);
    md_control_table_update_imu(&table,&d->last);
    printf("%s,%u,%d,%u,%u,%u,%u,%u\n",kind,index,ok,d->last.sample_count,
           d->last.status,d->last.quat_half[0],d->last.quat_half[1],d->last.quat_half[2]);
    if (table.bytes[136] != (uint8_t)d->last.sample_count ||
        table.bytes[137] != (uint8_t)(d->last.sample_count >> 8) ||
        table.bytes[138] != d->last.status) exit(2);
}

int main(void)
{
    fake_imu_t f={0};md_lsm6_t d={0};
    f.main_regs[0x0fu]=0x70u;
    d.user=&f;d.write=fake_imu_write;d.read=probe_read;d.delay_ms=fake_delay;
    if (!md_lsm6_init(&d)) return 1;
    f.main_regs[0x1bu]=1u;
    f.fifo_slot[0]=(uint8_t)(0x13u << 3);
    f.fifo_slot[3]=0xa8;f.fifo_slot[4]=0x39; /* binary16 ~sqrt(0.5) in y */
    puts("scenario,index,poll_success,counter,status,quat_x,quat_y,quat_z");
    report("new_sflp",0,&d,md_lsm6_poll(&d));
    for (unsigned i=1;i<=30;i++) report("empty_fifo",i,&d,md_lsm6_poll(&d));
    fail_gyro=1;
    report("gyro_read_failure",31,&d,md_lsm6_poll(&d));
    d.sample_count=65534u;
    for (unsigned i=0;i<3;i++) report("rollover",32+i,&d,md_lsm6_poll(&d));
    return 0;
}
