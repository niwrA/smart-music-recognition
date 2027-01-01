# MXL container interoperability and comparison input

The MusicXML 4.0 [container schema](https://www.w3.org/2021/06/musicxml40/listings/container.xsd/) defines a namespace-free `container` element without attributes. The previous native and hybrid writers instead used an ODF-style namespace and a version attribute; the old internal guard also required that form. Agreement with the guard therefore did not establish standard container compatibility.

Both writers now share `pack_musicxml`, which preserves the exact already-reviewed score bytes. It writes the stored ASCII mimetype first, then a namespace-free manifest and the deflated score. The separate export guard validates the actual local mimetype header, central directory, manifest structure, exact payload and ZIP integrity. Musical readback remains a separate check against the resolved model.

`read_musicxml_payload` is a comparison-only reader, not a proof of export conformance. It uses the first declared rootfile, as specified by [MusicXML 4.0](https://www.w3.org/2021/06/musicxml40/tutorial/compressed-mxl-files/), permits alternate renditions and historical archives without a mimetype, and accepts the exact namespace used by older SMR output. Duplicate ZIP names, ambiguous container structure, invalid primary paths, unsupported root types and oversized selected members fail explicitly. The default score payload limit is 64 MiB; the manifest limit is 1 MiB. No archive members are extracted to disk. Other media are not decompressed or evaluated. The returned bytes are not normalized, repaired or substituted by a fallback score.

Reproduce the original synthetic tests:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_mxl_container.py -v
PYTHONPATH=src python -m unittest discover -s tests -p test_native_export_guard.py -v
```

The local focused run passed 19 tests, including the independent two-staff chord, rest, grace, pitch and voice fixture, ZIP mutations, alternate renditions, and historical container readback. The full repository suite, private corpus, external application import and playback were not run in that environment. No claim of recognition accuracy or PlayScore parity follows from container validation.
