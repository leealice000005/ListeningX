/* ListeningX.app entry — Finder double-click safe.
 * Uses osascript "do shell script" so startup runs as the user.
 * Set LISTENINGX_START to the absolute path of start.sh before building. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
  const char *start = getenv("LISTENINGX_START");
  char script[8192];

  setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", 1);
  if (!start || !start[0]) {
    fprintf(stderr, "Set LISTENINGX_START to the absolute path of start.sh\n");
    return 1;
  }

  snprintf(
      script,
      sizeof script,
      "do shell script \"export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin; "
      "OPEN_BROWSER=1 %s\"",
      start);

  execl("/usr/bin/osascript", "osascript", "-e", script, (char *)NULL);
  return 1;
}
