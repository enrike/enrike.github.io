---
title: WireSampler
date: 2027-01-02
sections: software
date-approx: yes
summary: Spatial live-looping sampler with eight stereo buffers. Standalone and plugin.
code: https://github.com/enrike/WireSampler
download: https://github.com/enrike/WireSampler/releases
---

WireSampler is a live-looping sampler by ixi audio. Incoming sound is recorded into eight looping stereo buffers in succession. Each buffer is represented by a shape on a two-dimensional field: its position determines pitch and panning, its size controls volume, and its points create additional delayed and transposed voices. The movements of the shapes can be recorded and replayed.

![WireSampler — live-looping sampler interface](/media/wiresampler.webp)

WireSampler is a new C++ / JUCE version of Shell, a classic ixi software instrument originally developed in 2003 with Macromedia Director and Pure Data. It runs as a standalone application and as a VST3 or LV2 plugin on Windows, macOS and Linux, and as an AU plugin on macOS.
