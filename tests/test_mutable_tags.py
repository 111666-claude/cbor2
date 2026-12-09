from __future__ import annotations

from io import BytesIO

import pytest

from cbor2 import CBORDecoder, CBORTag, dumps, load, loads

# Unknown tag 4660 wrapping the map {"fooo": [1, 2, 3]}; the payload is exactly 13 CBOR bytes.
TAGGED_MAP_WITH_ARRAY = bytes.fromhex("d91234a164666f6f6f83010203")


def test_mutable_tags_decodes_nested_containers_as_mutable() -> None:
    tag = loads(TAGGED_MAP_WITH_ARRAY, mutable_tags=True)

    assert isinstance(tag, CBORTag)
    assert tag.tag == 4660
    assert type(tag.value) is dict
    assert type(tag.value["fooo"]) is list
    assert tag.value == {"fooo": [1, 2, 3]}

    # Modify nested containers and re-encode; the changes must survive a round trip.
    tag.value["fooo"].append(4)
    tag.value["nested"] = {"values": [9]}
    tag.value["nested"]["values"][0] = 7

    restored = loads(dumps(tag), mutable_tags=True)
    assert restored == CBORTag(4660, {"fooo": [1, 2, 3, 4], "nested": {"values": [7]}})


def test_mutable_tags_decodes_tagged_array_as_mutable() -> None:
    tag = loads(dumps(CBORTag(6000, [1, {"a": 2}])), mutable_tags=True)

    assert type(tag.value) is list
    assert type(tag.value[1]) is dict
    tag.value.append(3)
    tag.value[1]["a"] = 5

    assert loads(dumps(tag), mutable_tags=True).value == [1, {"a": 5}, 3]


def test_mutable_tags_defaults_to_immutable() -> None:
    tag = loads(TAGGED_MAP_WITH_ARRAY)
    assert type(tag.value) is not dict
    with pytest.raises(TypeError):
        tag.value["fooo"] = [0]

    with pytest.raises(AttributeError):
        tag.value["fooo"].append(4)

    array_tag = loads(dumps(CBORTag(6000, [1, 2])))
    assert type(array_tag.value) is tuple
    with pytest.raises(AttributeError):
        array_tag.value.append(3)  # type: ignore[attr-defined]

    assert loads(TAGGED_MAP_WITH_ARRAY, mutable_tags=False) == tag


def test_mutable_tags_with_immutable_flag_stays_immutable() -> None:
    tag = loads(TAGGED_MAP_WITH_ARRAY, immutable=True, mutable_tags=True)

    assert tag.value["fooo"] == (1, 2, 3)
    with pytest.raises(TypeError):
        tag.value["added"] = 1


def test_mutable_tags_keep_tagged_map_keys_hashable() -> None:
    # {CBORTag(999, {"a": 1}): 2}
    decoded = loads(bytes.fromhex("a1d903e7a161610102"), mutable_tags=True)

    assert type(decoded) is dict
    (key,) = decoded.keys()
    assert isinstance(key, CBORTag)
    assert type(key.value) is not dict
    with pytest.raises(TypeError):
        key.value["a"] = 2
    assert decoded[key] == 2

    # A tagged array used as a map key is decoded as a tuple so the tag stays hashable.
    array_keyed = loads(bytes.fromhex("a1d903e782010203"), mutable_tags=True)
    (array_key,) = array_keyed.keys()
    assert type(array_key.value) is tuple
    assert array_keyed[array_key] == 3

    assert loads(dumps(decoded), mutable_tags=True) == decoded


def test_mutable_tags_do_not_affect_plain_containers() -> None:
    decoded = loads(dumps({"a": [1, 2], "b": {"c": 3}}), mutable_tags=True)

    assert type(decoded) is dict
    assert type(decoded["a"]) is list
    assert type(decoded["b"]) is dict
    assert decoded == {"a": [1, 2], "b": {"c": 3}}


def test_mutable_tags_supported_by_load_and_streaming_decoder() -> None:
    assert load(BytesIO(TAGGED_MAP_WITH_ARRAY), mutable_tags=True).value == {"fooo": [1, 2, 3]}

    decoder = CBORDecoder(BytesIO(TAGGED_MAP_WITH_ARRAY), mutable_tags=True)
    assert decoder.mutable_tags is True
    assert type(decoder.decode().value) is dict

    # One decoder serves a sequence of concatenated tagged objects with the option applied
    # to every decode() call.
    stream = TAGGED_MAP_WITH_ARRAY + dumps(CBORTag(888, {"x": [1]}))
    streaming = CBORDecoder(BytesIO(stream), mutable_tags=True)
    first = streaming.decode()
    second = streaming.decode()
    assert type(first.value) is dict
    assert second.tag == 888
    assert type(second.value) is dict


def test_mutable_tags_per_decode_override() -> None:
    default_tag = CBORDecoder(BytesIO(TAGGED_MAP_WITH_ARRAY)).decode()
    with pytest.raises(TypeError):
        default_tag.value["fooo"] = [0]

    mutable_tag = CBORDecoder(BytesIO(TAGGED_MAP_WITH_ARRAY)).decode(mutable_tags=True)
    assert type(mutable_tag.value) is dict
    assert mutable_tag.value["fooo"] == [1, 2, 3]
