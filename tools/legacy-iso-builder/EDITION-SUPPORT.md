# Edition support

The portable app still takes only the source ISO. An edition catalog identifies
the complete original `boot.wim` and `install.wim` by byte size and SHA-256,
then expands the existing CPU patch recipe for every supported image.
The ISO filename and its `ei.cfg` edition label do not select a different CPU
patch. The catalog accepts only the exact WIM identities below.

## Windows 7 SP1 x86, English, 6.1.7601.17514

| Original/output index | Edition | Audited absent driver targets omitted |
| --- | --- | --- |
| 1 | Starter | 9 |
| 2 | Home Basic | 9 |
| 3 | Home Premium | 9 |
| 4 | Professional | 5 |
| 5 | Ultimate | 0 |

Both the 486 and native/OverDrive install WIMs retain these five images.
Each image uses its own original SYSTEM, SOFTWARE and BCD-template hives;
the declared compatibility edits are applied separately. Edition-specific
registry content is retained. Drivers absent from an edition are not added.
Every present patch target matches the binary revision used by the original
patches. All five editions share the same verified embedded WinRE source.

The output removes the Ultimate-only `sources/ei.cfg` setting so Setup can
offer the images already present in the WIM. Original image names and edition
metadata are preserved. The new medium still needs a guest installation test.

Original WIM identities:

- `boot.wim`: 144734333 bytes,
  SHA-256 `ba97ef3d61de9c8f9046c3bdd3dd4d55201b430830dfa69e4ab0b185762e3c7f`.
- `install.wim`: 2249015826 bytes,
  SHA-256 `0a0a750bb4bb8874d938685d3f405df4d0d0419f5c92b395e782c83c79c23920`.

An edition DVD whose two WIMs match this pair is accepted even when its
ISO hash or edition configuration differs. Other languages, servicing levels,
N editions, Enterprise and OEM recovery layouts need separate verified recipes.

## Windows Vista SP2 x86, English, 6.0.6002.18005

| Original/output index | Edition |
| --- | --- |
| 1 | Business |
| 2 | Home Basic |
| 3 | Home Premium |
| 4 | Ultimate |
| 5 | Home Basic N |
| 6 | Business N |
| 7 | Starter |

The multiedition original is `en_windows_vista_sp2_x86_dvd_342266.iso`, also
listed with `with_sp2` in its filename: 3243413504 bytes, SHA-256
`9c36fed4255bd05a8506b2da88f9aad73643395e155e609398aacd2b5276289c`.
Both CPU routes retain all seven images present in this source. Setup retains
its normal edition/product-key handling. Other languages or builds need their
own verified media identities.

- `boot.wim`: 134049457 bytes,
  SHA-256 `54b25faacfee37587ef8a6c012f267bb51eaf0a9dcf31b185c5d233e76ee6084`.
- `install.wim`: 2939013782 bytes,
  SHA-256 `221f11eb3b593c57be721bf08c779adf9bbe66709da087fddd0bec48c806ad42`.

The boot WIM and all binary inputs to the existing patches match the legacy
reference exactly. All seven editions also match the existing binary patch
targets, preserved native components and microcode inputs. No driver targets
are omitted. The previous single-edition Ultimate original remains supported
through the base recipe.

### Per-edition BCD identifiers

The active `BCD-Template` contains several Windows OS Loader entries. Three
identifiers differ between Ultimate and the other editions. Applying the
Ultimate key paths directly first failed with WinError 2 on Business.

The catalog binds those key paths to each source edition's existing objects.
Their description types, patch policies and original value preconditions were
verified. Ambiguous entries have identical policies and preconditions, so a
deterministic bijection applies the same edits to every corresponding entry.
Only key paths in changes and key creation are rebound. Patch values and
preconditions stay unchanged; original object identifiers and binary object
references are retained. The helper refuses payload references requiring a
different recipe. SYSTEM, SOFTWARE and SAM are retained from each edition.

See [Vista edition evidence](VISTA-EDITION-VALIDATION.json) for the original
hashes, the negative result, key bindings and independent registry/SKU checks.

## Preserved patches and verification

The multiedition expansion initially kept the base Ultimate profiles and four binary delta packages. Version 0.1.1 adds two [network CX8 packages](NETWORK-CX8.md) to these recipes.
Their GRUB boot resources, PIT clock, direct CX8 replacements and Pentium
OverDrive/native selection keep their existing identities and contracts.
`legacy_iso/editions.py` expands the image integration recipe; it does not
generate new instruction patches or change their offsets.

Every exported WIM is verified, every declared replacement is read back,
stock SAM/RPC defaults are checked for every install image, and the output
edition count and metadata are checked. Mastering checkpoints also pin the
edition catalog, so a changed recipe cannot resume a previous master silently.

The multiedition baseline for Windows 7 was checked against the accepted release
SHA-256 `02d6fdd4102c1a23252bf1c882ecd6341f9779416ddb6dba3eb186310abe4ee5`.

See [EXECUTABLE-VALIDATION.json](EXECUTABLE-VALIDATION.json) for the previous
multiedition build and [NETWORK-CX8-VALIDATION.json](NETWORK-CX8-VALIDATION.json) for 0.1.1. Microsoft documents the role of the edition
configuration file in [Windows Setup](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-setup-edition-configuration-and-product-id-files--eicfg-and-pidtxt).
