from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import replace
from datetime import UTC, datetime
from importlib import import_module
from typing import Any

from .input import (
    NormalizedBirthInput,
    normalize_birth_input,
    normalize_datetime,
    parse_birth_datetime,
)
from .pyhd_adapter import PYHD_UPSTREAM, load_pyhd_chart
from .schema import (
    ActivationRecord,
    CenterState,
    ChannelState,
    ChartSummary,
    DefinitionGroup,
    EngineInfo,
    GateActivationRef,
    GateState,
    HumanDesignChart,
    ImprintData,
    LabeledValue,
    VariableSet,
)

CENTER_DISPLAY_ORDER = {
    "head": 0,
    "ajna": 1,
    "throat": 2,
    "g": 3,
    "heart": 4,
    "spleen": 5,
    "solar-plexus": 6,
    "sacral": 7,
    "root": 8,
}

MOTOR_CENTERS = frozenset({"sacral", "root", "heart", "solar-plexus"})


def calculate_chart(
    birth_datetime: datetime | NormalizedBirthInput,
) -> HumanDesignChart:
    chart_cls, pyhd_version, engine_notes = load_pyhd_chart()
    if isinstance(birth_datetime, NormalizedBirthInput):
        normalized = birth_datetime
    else:
        normalized = normalize_birth_input(birth_datetime)
    birth_utc = normalize_datetime(normalized.birth_datetime_utc)
    raw_chart = chart_cls(birth_utc)
    constants = import_module("pyhd.constants")

    personality = _build_imprint("personality", raw_chart.personality)
    design = _build_imprint("design", raw_chart.design)
    centers = tuple(
        sorted(
            (
                CenterState(
                    code=_center_code(center),
                    label=_enum_label(center),
                    defined=center in raw_chart.centers,
                )
                for center in constants.Centers
            ),
            key=lambda center: CENTER_DISPLAY_ORDER.get(center.code, 999),
        )
    )

    definitions = tuple(
        DefinitionGroup(centers=tuple(_center_code(center) for center in group))
        for group in raw_chart.definitions
    )
    chart_type, authority = _type_and_authority(definitions, constants)
    chart_input = normalized.chart_input
    # A small ephemeris or time difference can move either Sun across a profile line.
    if any(
        _distance_to_line(activation.longitude, constants) < 0.001
        for imprint in (personality, design)
        for activation in imprint.activations if activation.planet_code == "sun"
    ):
        chart_input = replace(chart_input, warnings=chart_input.warnings + (
            "出生时间接近人生角色的分界，前后几分钟可能得到不同结果。请核对出生记录，或比较相邻时刻。",
        ))

    activations_by_gate: dict[int, list[ActivationRecord]] = defaultdict(list)
    for activation in personality.activations + design.activations:
        activations_by_gate[activation.gate].append(activation)

    return HumanDesignChart(
        generated_at_utc=datetime.now(UTC).isoformat(),
        birth_datetime_utc=personality.datetime_utc,
        design_datetime_utc=design.datetime_utc,
        input=chart_input,
        engine=EngineInfo(
            name="pyhd",
            version=pyhd_version,
            upstream=PYHD_UPSTREAM,
            notes=engine_notes,
        ),
        summary=ChartSummary(
            type=_enum_value(chart_type),
            strategy=_enum_value(chart_type.strategy),
            authority=_enum_value(authority),
            profile=_enum_value(raw_chart.profile),
            definition=_enum_value(raw_chart.definition_type),
            signature=_enum_value(chart_type.signature),
            not_self_theme=_enum_value(chart_type.not_self_theme),
            incarnation_cross=_enum_value(raw_chart.cross),
        ),
        variables=VariableSet(
            orientation=LabeledValue(
                code=_slug(str(raw_chart.variable_orientations)),
                label=str(raw_chart.variable_orientations),
            ),
            determination=_enum_value(raw_chart.determination),
            cognition=_enum_value(raw_chart.cognition),
            environment=_enum_value(raw_chart.environment),
            perspective=_enum_value(raw_chart.perspective),
            motivation=_enum_value(raw_chart.motivation),
            sense=_enum_value(raw_chart.sense),
        ),
        definitions=definitions,
        centers=centers,
        channels=tuple(
            ChannelState(
                code=channel.name,
                label=_enum_label(channel),
                gates=tuple(gate.num for gate in channel.gates),
                centers=tuple(_center_code(center) for center in channel.centers),
                channel_type=_enum_value(channel.channel_type),
                circuit=_enum_value(channel.circuit),
                circuit_group=_enum_value(channel.circuit_group),
                is_creative=bool(channel.is_creative),
            )
            for channel in raw_chart.channels
        ),
        activated_gates=tuple(
            GateState(
                gate=gate.num,
                label=str(gate.num),
                theme=gate.gate_of,
                title=gate.title,
                center=_center_code(gate.center),
                quarter=_enum_label(gate.quarter),
                channels=tuple(channel.name for channel in gate.channels),
                harmonic_gates=tuple(
                    sorted({channel.harmonic_gate(gate).num for channel in gate.channels})
                ),
                activations=tuple(
                    GateActivationRef(
                        imprint=activation.imprint,
                        planet_code=activation.planet_code,
                        planet_label=activation.planet_label,
                        line=activation.line,
                        color=activation.color,
                        tone=activation.tone,
                        base=activation.base,
                    )
                    for activation in activations_by_gate[gate.num]
                ),
            )
            for gate in raw_chart.gates
        ),
        personality=personality,
        design=design,
    )


def _distance_to_line(longitude: float, constants: Any) -> float:
    offset = (longitude - constants.GATE_WHEEL_START_DEGREES) % constants.LINE_SEGMENT
    return min(offset, constants.LINE_SEGMENT - offset)


def _type_and_authority(definitions: tuple[DefinitionGroup, ...], constants: Any) -> tuple[Any, Any]:
    """Use connected components, not just the presence of a motor and a throat."""
    types, authorities = constants.Types, constants.Authorities
    defined = {center for group in definitions for center in group.centers}
    if not defined:
        return types.REFLECTOR, authorities.LUNAR

    # A motor may connect indirectly. In a split chart the motor must belong
    # to the throat's component. The sacral itself is one of the four motors.
    throat = next((group.centers for group in definitions if "throat" in group.centers), ())
    manifests = not MOTOR_CENTERS.isdisjoint(throat)
    if "sacral" in defined:
        chart_type = types.MANIFESTING_GENERATOR if manifests else types.PURE_GENERATOR
    elif manifests:
        chart_type = types.MANIFESTOR
    elif defined & MOTOR_CENTERS:
        chart_type = types.ENERGY_PROJECTOR
    elif defined & {"g", "spleen"}:
        chart_type = types.CLASSIC_PROJECTOR
    else:
        chart_type = types.MENTAL_PROJECTOR

    if "solar-plexus" in defined:
        authority = authorities.SOLAR_PLEXUS
    elif "sacral" in defined:
        authority = authorities.SACRAL
    elif "spleen" in defined:
        authority = authorities.SPLENIC
    elif "heart" in defined:
        # Includes 25–51 via G to throat as well as a direct 21–45.
        authority = authorities.EGO_MANIFESTED if "heart" in throat else authorities.EGO_PROJECTED
    elif "g" in defined:
        authority = authorities.SELF_PROJECTED
    else:
        authority = authorities.OUTER_AUTHORITY
    return chart_type, authority


def _build_imprint(imprint_name: str, imprint: Any) -> ImprintData:
    return ImprintData(
        datetime_utc=normalize_datetime(imprint.dt).isoformat(),
        activations=tuple(
            ActivationRecord(
                imprint=imprint_name,
                planet_code=_enum_code(planet),
                planet_label=_enum_label(planet),
                planet_symbol=getattr(planet, "symbol", None),
                longitude=round(activation.longitude, 6),
                gate=activation.gate.num,
                gate_label=str(activation.gate.num),
                gate_theme=activation.gate.gate_of,
                gate_title=activation.gate.title,
                line=activation.line.num,
                color=activation.color.num,
                tone=activation.tone.num,
                base=activation.base.num,
            )
            for planet, activation in imprint.items()
        ),
    )


def _enum_value(value: Any) -> LabeledValue:
    return LabeledValue(code=_enum_code(value), label=_enum_label(value))


def _enum_code(value: Any) -> str:
    raw = getattr(value, "_key", None)
    if raw is None:
        raw = str(value)
    return _slug(str(raw).strip("_"))


def _center_code(center: Any) -> str:
    # The center is "spleen"; the Authority is "splenic".
    code = _enum_code(center)
    return "spleen" if code == "splenic" else code


def _enum_label(value: Any) -> str:
    return getattr(value, "full_name", str(value))


def _slug(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
