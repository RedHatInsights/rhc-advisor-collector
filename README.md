# rhc-advisor-collector

The Red Hat Advisor Collector (`com.redhat.advisor`) for [rhc](https://github.com/RedHatInsights/rhc).

## Architecture

* [Collector plugin](https://github.com/RedHatInsights/rhc/blob/main/doc/COLLECTORS.md) for `rhc`
    * `collector/com.redhat.advisor` — Collector executable. A thin Python wrapper script for
      `rhc_advisor_collector` that implements the required
      [plugin interface](https://github.com/RedHatInsights/rhc/blob/main/doc/COLLECTORS.md#collector-executable).
    * `collector/com.redhat.advisor.toml` — Collector definition (used by `rhc`).
    * `systemd/rhc-collector-com.redhat.advisor.service` — Systemd service unit for the collector.
    * `systemd/rhc-collector-com.redhat.advisor.timer` — Systemd timer unit for the collector.
* `config/rhc-advisor-collector.conf` — Default configuration file, installed to
  `/etc/rhc-advisor-collector/rhc-advisor-collector.conf`.
* `rhc_advisor_collector` — Python package that implements the collector CLI and
  collection mechanism.
* `selinux/` — SELinux policies for the collector.

The collection mechanism is based on
[insights-core](https://github.com/RedHatInsights/insights-core) and its SELinux policy. The
collector's SELinux policy transitions to the `insights_core_t` domain.

## Building

This is the upstream repository for the `rhc-advisor-collector` and `rhc-advisor-collector-selinux`
RPMs. To build the RPMs locally, use:

```shell
# Source0 only, from the committed tree; GIT_REF= selects another revision
make dist

# SRPM only
dnf -y install rpmdevtools
make srpm

# binary RPMs, compiled on this host
dnf -y install rpmdevtools systemd-rpm-macros selinux-policy-devel python3-devel insights-core-selinux
make rpm

# remove dist/, srpm/ and rpm/
make clean
```

### Package version

The package uses semantic versioning for official releases.

Package versions are stored as tags. The tag is the version (`x.y.z`, no `v` prefix).
The same version is used for the two RPMs and the Python package `rhc_advisor_collector`.

Building a tagged commit builds the tag version. A synthetic snapshot version
(`0.0.0.dev.g<short_commit_hash>`) is created for commits without a tag.

Check what a given build resolves to with:

```shell
make print-version
```

## Installation

```
# install RPMs
dnf install rpm/noarch/rhc-advisor-collector*

# enable the collector
rhc collector enable com.redhat.advisor
systemctl daemon-reload
```

### Manual Execution

```
# collect data to the current working directory (no SELinux confinement)
/usr/libexec/rhc/collectors/com.redhat.advisor collect

# run rhc collection (no SELinux confinement)
/usr/libexec/rhc/rhc-collector run com.redhat.advisor

# run rhc collection (with SELinux confinement)
systemctl start rhc-collector-com.redhat.advisor
```

## Releasing

1. Decide a version (`x.y.z`, no `v` prefix).
2. Update the changelog in `rhc-advisor-collector.spec` (use the version from step 1).
3. Commit the updated RPM spec file.
4. Tag the commit (use the version from step 1).
5. `make srpm`

## License

Apache-2.0. See [LICENSE](LICENSE).
