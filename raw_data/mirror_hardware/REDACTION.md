# Redaction of the Helios-1 job exports

Before publication, the following were removed from these exports:

- the user-account records of the job service (`included` entries of type `user`: account name, email and organization identifier);
- the identifiers of the job, project, system, program and backend-snapshot records, the `relationships` between them and all `links` to the job service's API;
- in the Steane export with 160 gates, the `source_result_ids` of the partial downloads merged into each item.

The shot records (`items[i]["response"]["data"]["attributes"]["results"]`) are identical to the original download, and so are the per-result identifiers `result_id` and `job_item_integer_id`. The decoder replays in `raw_data/bootstrap_decoder_timing/` refer to results by `result_id`; the Frontier records in `raw_data/frontier_postselection/` refer to shots by `job_item` (the `job_item_integer_id`) and `shot_id`. The names, timestamps, backend configuration and backend snapshot (device, gate set and noise specification) are kept.

The bootstrap-decoder replay (`raw_data/bootstrap_decoder_timing/results*/*/input.json` and `summary.json`) and the Steane decoder replay (`raw_data/mirror_decoder_replay/steane_window3_*_replay_timing.json`) were run on the original exports, and the `sha256` they record is that of the original decompressed JSON. The exception is the earlier bootstrap-decoder replay of a 705-shot snapshot of the 6.6.6 export with 40 gates in `results/` (see `raw_data/bootstrap_decoder_timing/README.md`), whose recorded `sha256` is not in the table. The bootstrap-decoder replay of the 6.6.6 export with 640 gates in `results_666_320_640/` used the earlier downloads of 6 and 7 Dec (58 shots, original JSON SHA-256 `5af44a82ab9465f2a5afe20bb1c30a1e0a2e8f59a2a960032e8ea0408415c966`), whose shot records are the first 53 and 5 shots of the two job items of the shipped export. The bootstrap-decoder replays of the 6.6.6 exports with 640 and 1000 gates in `results_666_640/` and `results_666_1000/` used the downloads of 11 to 14 Dec (150 and 100 shots, original JSON SHA-256 `a1f2b894c3de8aec7cc43263ebb3395219b8f3c3fdf4737ab2126ceefcb915e3` and `bc2af19812cbdf2fa612cd2a91a0ef2c170726788e73c039e412435148196b24`), whose shot records are all shots of the four job items of the shipped 640-gate export and of the two job items of the shipped 1000-gate export. The table gives, for each file, that hash, the hash of the redacted decompressed JSON, and the hash of the shot records, which is the same before and after the redaction.

| File | Original JSON (SHA-256) | Redacted JSON (SHA-256) | Shot records (SHA-256) |
|---|---|---|---|
| `488_t_n_160_escalation_cap_1.json.gz` | `bb80eef1d55616ea1ae5fd473409e14949c8436bc42db65fbad5ebc67481f9e8` | `d7b5738c7848f200f80a99ce02bf007284126bb764db5d959310406d3da79cff` | `ffd95160c416f6c521822bcca760fe48f8be85bef43887672407164679c605f6` |
| `488_t_n_40_escalation_cap_1.json.gz` | `d4f9c1af5c4fc99a1c5ad38f596e9ce76a82bb9330b0da37115af467768ef1fc` | `1ea00ba927a67d8be261b7c3ceae92cb3387a3b8d0fbbf6d7107d29c7ac60910` | `9f905bac5a6e1ac34c76b57b597559f20b18877ec21513316c64160870cf4b1f` |
| `488_t_n_80_escalation_cap_1.json.gz` | `e59528f8b27785ed8ac5ea2fe055825ae7fdd9f74ee8b79ca68c95955ee49247` | `63966a04515a46abac005b8017c73f9d01d592c216e50c39e30a6e2343f16954` | `6f0acb66f82d683e91e932c17b8f5eceeceda461addb5f9237cb1c41bf094a13` |
| `666_t_n_1000_escalation_cap_1.json.gz` | `5e81f3b7e39a272fb14a592d12e85c0bb0e68f87708fe5a54749e914f831c977` | `00b9337316cad04843e833273a5d49826733588243adcbeb84ad57cb13ae9cf6` | `a5ec97695f5e9279debb0d46417b90284a5225bb9461314b046f1cb3261ebdf0` |
| `666_t_n_160_escalation_cap_1.json.gz` | `7fb1a5ef9d50a2f7102f36a6c295b2cb47599e478bdaed047410261d86dceaed` | `b7c5efcb8641935b02ebb9ff1f8f999002a123dd12b6c73c3467745a36f15090` | `a20647ed937d8cb63bfb64143efe56d23f553e3a330f7e882c615cb39d181df1` |
| `666_t_n_320_escalation_cap_1.json.gz` | `03dd9d2468ed4fe0794c5530e253afd6827811cdd62f5aa93df87a9c28e05ecb` | `88f8eaacb5fe0e8d44b638501782d783f2f132fd86da7e05ee91f53630cc4778` | `e893d80cced4011a8059ba13ba2269296099f85e94706f243f2a97c4a617c5ec` |
| `666_t_n_640_escalation_cap_1.json.gz` | `1c537915aa03d361d06bf7cef376acb19a07c6677250a846a25552c203659e6a` | `137db8ba1b2f0f806dd878d88c9b64b8727ff902d7882fe2dc43f9b406644458` | `6f61c9a97d1ff067af808305a10f768c4b08bfbeb386f4bb34d5b2efb0827aff` |
| `666_t_n_40_escalation_cap_1.json.gz` | `43fa27260c7fa1db3a0fbd5e7b192e956a1fb795e1876788688719c348571c3a` | `519bdbe16efcdb2ce7ad0488832a53cf3b778be07ffebaa2be5c916e71043940` | `f9382aa848dc0ef5dbf454c3fbde997b33722da7e66ce8b0ebad803d6b1ff387` |
| `666_t_n_80_escalation_cap_1.json.gz` | `32ae873da1e864d933047a2b1878d1ec3f81036d8b17c652b936d177c5fc3491` | `6367eb86ebc81579846a06d080d4392a2935cec5b2e459fa4194218311e81576` | `9c8d29e702b6ec1b487e2a9a6d976746aecac4baeec439b2a288351343790dca` |
| `steane_t_n_160_escalation_cap_1.json.gz` | `132bf2d43d354f5b43df424aebfd7484409d65c556f0538d50318cf56fd969dd` | `c5a23bc1d4b9f462427ae9f2919a93265abf0f560dddf23312addf80b482bcc6` | `7d252674f0baf8ccd9001953152e0f9aca7b048cef30ee3811bf703d346ca4b3` |
| `steane_t_n_40_escalation_cap_1.json.gz` | `e566a9237d6ec232aab392c0cbe9fe7de69b41b261fae1c6a8e2857e375deb3c` | `03622fff796596ea16e62957a9dbfc746d5c64b34778f556daf7c61a91455206` | `f5cc4be79be33b9893fc47773bc9a5a8f3f791f7b27f8a0b9ff5f3c33119d574` |
| `steane_t_n_80_escalation_cap_1.json.gz` | `fadf67427d080504030dac7674b4201b0df1e90e5816f53fd6260dcbaff43eba` | `5905e0c07177a55354bbf60f70a14518052c4912833281d730ecf7e8c6a7afbe` | `d2d06483718894683034e96d1022b44813326fa01c61817c4db5633f10676df5` |

The shot-record hash is computed as follows:

```python
import gzip, hashlib, json

export = json.load(gzip.open("raw_data/mirror_hardware/steane_t_n_40_escalation_cap_1.json.gz"))
records = [r for item in export["items"] for r in item["response"]["data"]["attributes"]["results"]]
print(hashlib.sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest())
```
