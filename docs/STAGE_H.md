# Stage H — read-only system diagnostics

## Objective

Give the user a clear, one-time view of local resource use without background monitoring, model access, or persistence.

## Implemented

- A user-triggered **System** action in the desktop footer.
- CPU utilization and logical processor count.
- Physical memory use and available memory.
- System-drive capacity and free space.
- Optional NVIDIA GPU utilization, memory use, and temperature when `nvidia-smi` is available.
- NVIDIA telemetry uses a fixed argument list, no shell, a two-second timeout, and bounded output.
- Metrics run off the API event loop and are not written to the activity log, saved to memory, or sent to the model.
- Hostname, account name, serial numbers, and user file paths are not returned.

## Limits

- NVIDIA telemetry is optional and may be unavailable if the driver utility is missing or inaccessible.
- This does not yet provide AMD GPU telemetry, per-process inspection, crash diagnosis, automatic alerts, or performance recommendations.
- Resource readings are snapshots and are not proof of a hardware fault.
- The endpoint is protected by the desktop session token when launched through the desktop app.

## Acceptance gate

- [ ] Linux and Windows lint/format/tests pass.
- [ ] Dependency audit passes with psutil included.
- [ ] Full-history secret scan passes.
- [ ] Target MSI laptop reports expected CPU, memory, disk, and RTX 5080 data.
- [ ] Verify that the diagnostics view remains read-only and is not persisted.
