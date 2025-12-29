"""GPU monitoring module."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Callable, List, Optional

from .logger import get_logger

logger = get_logger(__name__)


class GPUNotAvailableError(Exception):
    """GPU not available error."""


@dataclass
class GPUUsage:
    """GPU usage information."""

    total_mib: int
    used_mib: int
    free_mib: int
    utilization_percent: float
    temperature_celsius: int

    @property
    def usage_percent(self) -> float:
        """Calculate usage percentage."""
        if self.total_mib == 0:
            return 0.0
        return (self.used_mib / self.total_mib) * 100.0


class GPUMonitor:
    """GPU monitor for NVIDIA GPUs using nvidia-smi."""

    def __init__(
        self,
        threshold_mib: int = 20000,
        check_interval: float = 5.0,
    ):
        """Initialize GPU monitor.

        Args:
            threshold_mib: Memory threshold in MiB
            check_interval: Check interval in seconds
        """
        self.threshold_mib = threshold_mib
        self.check_interval = check_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callbacks: List[Callable[[GPUUsage], None]] = []

    def start(self) -> None:
        """Start monitoring in background thread.

        Raises:
            RuntimeError: If already running
        """
        if self._running:
            raise RuntimeError("Monitor is already running")

        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        logger.info("GPU monitor started")

    def stop(self) -> None:
        """Stop monitoring.

        Raises:
            RuntimeError: If not running
        """
        if not self._running:
            raise RuntimeError("Monitor is not running")

        self._running = False
        if self._thread:
            self._thread.join(timeout=self.check_interval * 2)
        logger.info("GPU monitor stopped")

    def get_usage(self) -> GPUUsage:
        """Get current GPU usage.

        Returns:
            GPU usage information

        Raises:
            GPUNotAvailableError: If nvidia-smi is not available
        """
        try:
            # Query nvidia-smi for memory and utilization info
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=5,
            )

            # Parse output
            values = result.stdout.strip().split(",")
            if len(values) != 5:
                raise GPUNotAvailableError(f"Unexpected nvidia-smi output: {result.stdout}")

            return GPUUsage(
                total_mib=int(values[0].strip()),
                used_mib=int(values[1].strip()),
                free_mib=int(values[2].strip()),
                utilization_percent=float(values[3].strip()),
                temperature_celsius=int(values[4].strip()),
            )

        except FileNotFoundError:
            raise GPUNotAvailableError("nvidia-smi command not found")
        except subprocess.CalledProcessError as e:
            raise GPUNotAvailableError(f"nvidia-smi failed: {e}")
        except (ValueError, IndexError) as e:
            raise GPUNotAvailableError(f"Failed to parse nvidia-smi output: {e}")

    def on_threshold(self, callback: Callable[[GPUUsage], None]) -> None:
        """Register callback for threshold events.

        Args:
            callback: Callback function to call when threshold is exceeded
        """
        self._callbacks.append(callback)

    def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self._running:
            try:
                usage = self.get_usage()

                # Check threshold
                if usage.used_mib >= self.threshold_mib:
                    logger.warning(
                        f"GPU memory usage exceeded threshold: "
                        f"{usage.used_mib} MiB >= {self.threshold_mib} MiB "
                        f"({usage.usage_percent:.1f}%)"
                    )
                    self._notify_callbacks(usage)

                # Log periodic status
                logger.debug(
                    f"GPU: {usage.used_mib}/{usage.total_mib} MiB "
                    f"({usage.usage_percent:.1f}%), "
                    f"{usage.utilization_percent:.1f}% util, "
                    f"{usage.temperature_celsius}°C"
                )

            except GPUNotAvailableError as e:
                logger.error(f"GPU monitoring error: {e}")
                # Continue monitoring even if temporary failure

            except Exception as e:
                logger.exception(f"Unexpected error in GPU monitor: {e}")

            time.sleep(self.check_interval)

    def _notify_callbacks(self, usage: GPUUsage) -> None:
        """Notify registered callbacks.

        Args:
            usage: Current GPU usage
        """
        for callback in self._callbacks:
            try:
                callback(usage)
            except Exception as e:
                logger.exception(f"Error in GPU monitor callback: {e}")
