# Online workshop reader

[Issue 40](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/40) covers the workshop reading experience and the organizer's recording. The existing guide had a small link and used a separate browser tab. Participants need to keep their place and retain their draft while switching between the instructions and the two tools.

The event site now has a primary guide tab at `/#guide`. It loads the existing standalone `/guide` on demand and builds a desktop step list or mobile selector from its headings. Only the guide response allows same-origin framing. Inside the reader, the two links to the workshop tools return to the existing tab. Console links and the independent reading option open separately. The original root domain form and direct configuration and domain links remain unchanged.

The guide, PDF and offline downloads share their existing source. This change requires no participant-side deployment. Publication and playback of the recording depend on the organizer supplying a source.
