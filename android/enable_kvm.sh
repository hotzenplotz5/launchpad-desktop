#!/usr/bin/env bash
set -euo pipefail
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules
sudo udevadm control --reload-rules
if [ ! -c /dev/kvm ]; then
  sudo modprobe kvm || true
  if grep -qw vmx /proc/cpuinfo; then
    sudo modprobe kvm_intel || true
  elif grep -qw svm /proc/cpuinfo; then
    sudo modprobe kvm_amd || true
  fi
fi
sudo udevadm trigger --name-match=kvm
sudo udevadm settle --timeout=15
if [ -c /dev/kvm ]; then
  sudo chmod a+rw /dev/kvm
fi
if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
  echo "KVM available on runner"
else
  echo "::warning::KVM unavailable; emulator runner will use software CPU emulation"
fi
