/* Static builds have no liblog.a. Send text records to Android's logd. */
#include <android/log.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

int __android_log_buf_write(int id, int priority, const char *tag, const char *text)
{
	struct sockaddr_un addr = { .sun_family = AF_UNIX, .sun_path = "/dev/socket/logdw" };
	struct timespec now;
	struct __attribute__((packed)) {
		uint8_t id;
		uint16_t tid;
		uint32_t sec, nsec;
		uint8_t priority;
	} header;
	struct iovec parts[] = {
		{ &header, sizeof(header) },
		{ (void *)tag, strlen(tag) + 1 },
		{ (void *)text, strlen(text) + 1 },
	};
	struct msghdr msg = { .msg_name = &addr, .msg_namelen = sizeof(addr),
		.msg_iov = parts, .msg_iovlen = 3 };
	int fd, rc;

	if (clock_gettime(CLOCK_REALTIME, &now))
		return -1;
	header.id = id;
	header.tid = gettid();
	header.sec = now.tv_sec;
	header.nsec = now.tv_nsec;
	header.priority = priority;
	fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
	if (fd < 0)
		return -1;
	rc = sendmsg(fd, &msg, MSG_NOSIGNAL);
	close(fd);
	return rc;
}
