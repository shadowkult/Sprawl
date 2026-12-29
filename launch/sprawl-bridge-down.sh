#!/usr/bin/env bash
pkill -f "bridge-serve" && echo "bridge stopped" || echo "no bridge running"
