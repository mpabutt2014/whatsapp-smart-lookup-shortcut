#!/usr/bin/env python3
"""
WhatsApp Smart Lookup & Launcher — 100% Free, Zero-Config, Zero-API-Key Edition
===============================================================================
Generates a clean, Apple-signed iPhone Shortcut (.shortcut) requiring ZERO API keys,
ZERO paid services, and ZERO manual country-code setup:
  1. Native Phone Extraction (NSDataDetector) for Share Sheet & Clipboard + Input Box
  2. Arabic-Indic (٠-٩) & Persian (۰-۹) Numeral Normalization + Bidi Marker Stripping
  3. Prefix-Intent + E.164 Length-Aware Classifier (explicit +/00, trunk 0, bare local
     numbers without 0, and bare international numbers)
  4. Zero-Config 3-Tier Automatic Country Code Detector (100% Free, No API Key):
       - Tier 1: Native iOS CoreLocation (Three Kilometers coarse accuracy -> Country)
       - Tier 2: Free keyless IP-geo fallback (ipwho.is, guarded by External IP check)
       - Tier 3: Offline manual prompt only if both Location Services and Internet are off
  5. Offline ITU-T E.164 Country, Flag & Per-Country Length Validator (230+ countries):
       - Splits cleanly into '+Code Subscriber'
       - Flags valid per-country digit length vs. unusual length (catches typos offline!)
       - Includes 1-tap 'Change Country Code' override
  6. Native vCard 3.0 Contact Saving (Quick Look -> Create New / Add to Existing Contact)
  7. Explicit WhatsApp Account Switcher (WhatsApp natively verifies registration on open):
       - WhatsApp Business  -> whatsapp-smb://send?phone=...
       - Normal WhatsApp    -> whatsapp-consumer://send?phone=...
       - Universal Fallback -> https://wa.me/...

Usage:
  python3 build_shortcut.py --test
  python3 build_shortcut.py --output WhatsApp_Smart_Lookup_unsigned.shortcut
"""

from __future__ import annotations

import argparse
import json
import plistlib
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

# Release / Self-Updater Constants (Single Source of Truth)
DEFAULT_VERSION = "1.1.0"
DEFAULT_RELEASE_NOTES = (
    "Added built-in GitHub self-updater: silent once-per-day update check, "
    "manual 'Check for Update' button, and 1-tap Replace on iPhone."
)
GITHUB_REPO = "mpabutt2014/whatsapp-smart-lookup-shortcut"
VERSION_MANIFEST_URL = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/version.json"
LATEST_SHORTCUT_URL = f"https://github.com/{GITHUB_REPO}/releases/latest/download/WhatsApp_Smart_Lookup.shortcut"
SEMVER_REGEX = r"^[0-9]+\.[0-9]+\.[0-9]+$"
TRUSTED_DOWNLOAD_URL_REGEX = rf"^https://github\.com/{re.escape(GITHUB_REPO)}/.+\.shortcut$"
UPDATE_CACHE_PATH = "WhatsAppSmartLookup/last_check.txt"


# ---------------------------------------------------------------------------
# Single Source of Truth: ITU-T E.164 Country Metadata
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CountryEntry:
    code: str
    iso2: str
    name: str
    flag: str
    e164_lengths: tuple[int, ...]  # Valid TOTAL international E.164 digit lengths (including calling code)
    aliases: tuple[str, ...] = ()

    @property
    def display_label(self) -> str:
        if len(self.code) == 4 and self.code.startswith("1"):
            return f"{self.flag} {self.name} (+1-{self.code[1:]})"
        if self.code in ("76", "77"):
            return f"{self.flag} {self.name} (+7)"
        return f"{self.flag} {self.name} (+{self.code})"


def _r(lo: int, hi: int | None = None) -> tuple[int, ...]:
    return tuple(range(lo, (hi if hi is not None else lo) + 1))


COUNTRIES: tuple[CountryEntry, ...] = (
    # --- 1-digit codes ---
    CountryEntry("1", "US", "United States / Canada", "🇺🇸", _r(11), (
        "United States", "United States of America", "USA", "U.S.", "U.S.A.", "Canada", "CA",
    )),
    CountryEntry("7", "RU", "Russia", "🇷🇺", _r(11), ("Russian Federation",)),

    # --- 2-digit Kazakhstan disambiguation (+76/+77) ---
    CountryEntry("76", "KZ", "Kazakhstan", "🇰🇿", _r(11)),
    CountryEntry("77", "KZ", "Kazakhstan", "🇰🇿", _r(11)),

    # --- 2-digit codes ---
    CountryEntry("20", "EG", "Egypt", "🇪🇬", _r(11, 12)),
    CountryEntry("27", "ZA", "South Africa", "🇿🇦", _r(11)),
    CountryEntry("30", "GR", "Greece", "🇬🇷", _r(12)),
    CountryEntry("31", "NL", "Netherlands", "🇳🇱", _r(11), ("Holland", "The Netherlands")),
    CountryEntry("32", "BE", "Belgium", "🇧🇪", _r(10, 11)),
    CountryEntry("33", "FR", "France", "🇫🇷", _r(11)),
    CountryEntry("34", "ES", "Spain", "🇪🇸", _r(11)),
    CountryEntry("36", "HU", "Hungary", "🇭🇺", _r(10, 11)),
    CountryEntry("39", "IT", "Italy", "🇮🇹", _r(11, 12)),
    CountryEntry("40", "RO", "Romania", "🇷🇴", _r(11)),
    CountryEntry("41", "CH", "Switzerland", "🇨🇭", _r(11)),
    CountryEntry("43", "AT", "Austria", "🇦🇹", _r(12, 13)),
    CountryEntry("44", "GB", "United Kingdom", "🇬🇧", _r(11, 12), ("UK", "Great Britain", "England", "Scotland", "Wales")),
    CountryEntry("45", "DK", "Denmark", "🇩🇰", _r(10)),
    CountryEntry("46", "SE", "Sweden", "🇸🇪", _r(11, 12)),
    CountryEntry("47", "NO", "Norway", "🇳🇴", _r(10)),
    CountryEntry("48", "PL", "Poland", "🇵🇱", _r(11)),
    CountryEntry("49", "DE", "Germany", "🇩🇪", _r(12, 13)),
    CountryEntry("51", "PE", "Peru", "🇵🇪", _r(11)),
    CountryEntry("52", "MX", "Mexico", "🇲🇽", _r(12)),
    CountryEntry("53", "CU", "Cuba", "🇨🇺", _r(10)),
    CountryEntry("54", "AR", "Argentina", "🇦🇷", _r(12, 13)),
    CountryEntry("55", "BR", "Brazil", "🇧🇷", _r(12, 13)),
    CountryEntry("56", "CL", "Chile", "🇨🇱", _r(11)),
    CountryEntry("57", "CO", "Colombia", "🇨🇴", _r(12)),
    CountryEntry("58", "VE", "Venezuela", "🇻🇪", _r(12)),
    CountryEntry("60", "MY", "Malaysia", "🇲🇾", _r(11, 12)),
    CountryEntry("61", "AU", "Australia", "🇦🇺", _r(11)),
    CountryEntry("62", "ID", "Indonesia", "🇮🇩", _r(11, 13)),
    CountryEntry("63", "PH", "Philippines", "🇵🇭", _r(12)),
    CountryEntry("64", "NZ", "New Zealand", "🇳🇿", _r(10, 12)),
    CountryEntry("65", "SG", "Singapore", "🇸🇬", _r(10)),
    CountryEntry("66", "TH", "Thailand", "🇹🇭", _r(11)),
    CountryEntry("81", "JP", "Japan", "🇯🇵", _r(11, 12)),
    CountryEntry("82", "KR", "South Korea", "🇰🇷", _r(11, 12), ("Korea", "Republic of Korea")),
    CountryEntry("84", "VN", "Vietnam", "🇻🇳", _r(11, 12), ("Viet Nam",)),
    CountryEntry("86", "CN", "China", "🇨🇳", _r(13), ("China mainland", "People's Republic of China")),
    CountryEntry("90", "TR", "Turkey", "🇹🇷", _r(12), ("Türkiye", "Turkiye")),
    CountryEntry("91", "IN", "India", "🇮🇳", _r(12)),
    CountryEntry("92", "PK", "Pakistan", "🇵🇰", _r(12)),
    CountryEntry("93", "AF", "Afghanistan", "🇦🇫", _r(11)),
    CountryEntry("94", "LK", "Sri Lanka", "🇱🇰", _r(11)),
    CountryEntry("95", "MM", "Myanmar", "🇲🇲", _r(10, 12), ("Burma",)),
    CountryEntry("98", "IR", "Iran", "🇮🇷", _r(12)),

    # --- 3-digit codes — Middle East & Central/South/East Asia ---
    CountryEntry("850", "KP", "North Korea", "🇰🇵", _r(11, 13)),
    CountryEntry("852", "HK", "Hong Kong", "🇭🇰", _r(11), ("Hong Kong SAR",)),
    CountryEntry("853", "MO", "Macau", "🇲🇴", _r(11), ("Macao", "Macao SAR")),
    CountryEntry("855", "KH", "Cambodia", "🇰🇭", _r(11, 12)),
    CountryEntry("856", "LA", "Laos", "🇱🇦", _r(11, 13), ("Lao PDR",)),
    CountryEntry("880", "BD", "Bangladesh", "🇧🇩", _r(13)),
    CountryEntry("886", "TW", "Taiwan", "🇹🇼", _r(12)),
    CountryEntry("960", "MV", "Maldives", "🇲🇻", _r(10)),
    CountryEntry("961", "LB", "Lebanon", "🇱🇧", _r(10, 11)),
    CountryEntry("962", "JO", "Jordan", "🇯🇴", _r(12)),
    CountryEntry("963", "SY", "Syria", "🇸🇾", _r(12)),
    CountryEntry("964", "IQ", "Iraq", "🇮🇶", _r(13)),
    CountryEntry("965", "KW", "Kuwait", "🇰🇼", _r(11)),
    CountryEntry("966", "SA", "Saudi Arabia", "🇸🇦", _r(12), ("KSA", "Kingdom of Saudi Arabia")),
    CountryEntry("967", "YE", "Yemen", "🇾🇪", _r(12)),
    CountryEntry("968", "OM", "Oman", "🇴🇲", _r(11)),
    CountryEntry("970", "PS", "Palestine", "🇵🇸", _r(12), ("Palestinian Territories",)),
    CountryEntry("971", "AE", "United Arab Emirates", "🇦🇪", _r(12), ("UAE", "U.A.E.")),
    CountryEntry("972", "IL", "Israel", "🇮🇱", _r(12)),
    CountryEntry("973", "BH", "Bahrain", "🇧🇭", _r(11)),
    CountryEntry("974", "QA", "Qatar", "🇶🇦", _r(11)),
    CountryEntry("975", "BT", "Bhutan", "🇧🇹", _r(11)),
    CountryEntry("976", "MN", "Mongolia", "🇲🇳", _r(11)),
    CountryEntry("977", "NP", "Nepal", "🇳🇵", _r(13)),
    CountryEntry("992", "TJ", "Tajikistan", "🇹🇯", _r(12)),
    CountryEntry("993", "TM", "Turkmenistan", "🇹🇲", _r(11)),
    CountryEntry("994", "AZ", "Azerbaijan", "🇦🇿", _r(12)),
    CountryEntry("995", "GE", "Georgia", "🇬🇪", _r(12)),
    CountryEntry("996", "KG", "Kyrgyzstan", "🇰🇬", _r(12)),
    CountryEntry("998", "UZ", "Uzbekistan", "🇺🇿", _r(12)),

    # --- 3-digit codes — Africa ---
    CountryEntry("211", "SS", "South Sudan", "🇸🇸", _r(12)),
    CountryEntry("212", "MA", "Morocco", "🇲🇦", _r(12)),
    CountryEntry("213", "DZ", "Algeria", "🇩🇿", _r(12)),
    CountryEntry("216", "TN", "Tunisia", "🇹🇳", _r(11)),
    CountryEntry("218", "LY", "Libya", "🇱🇾", _r(12)),
    CountryEntry("220", "GM", "Gambia", "🇬🇲", _r(10), ("The Gambia",)),
    CountryEntry("221", "SN", "Senegal", "🇸🇳", _r(12)),
    CountryEntry("222", "MR", "Mauritania", "🇲🇷", _r(11)),
    CountryEntry("223", "ML", "Mali", "🇲🇱", _r(11)),
    CountryEntry("224", "GN", "Guinea", "🇬🇳", _r(12)),
    CountryEntry("225", "CI", "Ivory Coast", "🇨🇮", _r(13), ("Côte d'Ivoire", "Cote d'Ivoire")),
    CountryEntry("226", "BF", "Burkina Faso", "🇧🇫", _r(11)),
    CountryEntry("227", "NE", "Niger", "🇳🇪", _r(11)),
    CountryEntry("228", "TG", "Togo", "🇹🇬", _r(11)),
    CountryEntry("229", "BJ", "Benin", "🇧🇯", _r(11, 13)),
    CountryEntry("230", "MU", "Mauritius", "🇲🇺", _r(11)),
    CountryEntry("231", "LR", "Liberia", "🇱🇷", _r(11, 12)),
    CountryEntry("232", "SL", "Sierra Leone", "🇸🇱", _r(11)),
    CountryEntry("233", "GH", "Ghana", "🇬🇭", _r(12)),
    CountryEntry("234", "NG", "Nigeria", "🇳🇬", _r(13)),
    CountryEntry("235", "TD", "Chad", "🇹🇩", _r(11)),
    CountryEntry("236", "CF", "Central African Republic", "🇨🇫", _r(11)),
    CountryEntry("237", "CM", "Cameroon", "🇨🇲", _r(12)),
    CountryEntry("238", "CV", "Cape Verde", "🇨🇻", _r(10), ("Cabo Verde",)),
    CountryEntry("239", "ST", "Sao Tome and Principe", "🇸🇹", _r(10)),
    CountryEntry("240", "GQ", "Equatorial Guinea", "🇬🇶", _r(12)),
    CountryEntry("241", "GA", "Gabon", "🇬🇦", _r(11)),
    CountryEntry("242", "CG", "Republic of the Congo", "🇨🇬", _r(12), ("Congo",)),
    CountryEntry("243", "CD", "DR Congo", "🇨🇩", _r(12), ("Democratic Republic of the Congo", "Congo - Kinshasa")),
    CountryEntry("244", "AO", "Angola", "🇦🇴", _r(12)),
    CountryEntry("245", "GW", "Guinea-Bissau", "🇬🇼", _r(12)),
    CountryEntry("246", "IO", "British Indian Ocean Territory", "🇮🇴", _r(10)),
    CountryEntry("248", "SC", "Seychelles", "🇸🇨", _r(10)),
    CountryEntry("249", "SD", "Sudan", "🇸🇩", _r(12)),
    CountryEntry("250", "RW", "Rwanda", "🇷🇼", _r(12)),
    CountryEntry("251", "ET", "Ethiopia", "🇪🇹", _r(12)),
    CountryEntry("252", "SO", "Somalia", "🇸🇴", _r(11, 12)),
    CountryEntry("253", "DJ", "Djibouti", "🇩🇯", _r(11)),
    CountryEntry("254", "KE", "Kenya", "🇰🇪", _r(12)),
    CountryEntry("255", "TZ", "Tanzania", "🇹🇿", _r(12)),
    CountryEntry("256", "UG", "Uganda", "🇺🇬", _r(12)),
    CountryEntry("257", "BI", "Burundi", "🇧🇮", _r(11)),
    CountryEntry("258", "MZ", "Mozambique", "🇲🇿", _r(12)),
    CountryEntry("260", "ZM", "Zambia", "🇿🇲", _r(12)),
    CountryEntry("261", "MG", "Madagascar", "🇲🇬", _r(12)),
    CountryEntry("262", "RE", "Reunion", "🇷🇪", _r(12), ("Réunion", "Mayotte")),
    CountryEntry("263", "ZW", "Zimbabwe", "🇿🇼", _r(12)),
    CountryEntry("264", "NA", "Namibia", "🇳🇦", _r(12)),
    CountryEntry("265", "MW", "Malawi", "🇲🇼", _r(12)),
    CountryEntry("266", "LS", "Lesotho", "🇱🇸", _r(11)),
    CountryEntry("267", "BW", "Botswana", "🇧🇼", _r(11)),
    CountryEntry("268", "SZ", "Eswatini", "🇸🇿", _r(11), ("Swaziland",)),
    CountryEntry("269", "KM", "Comoros", "🇰🇲", _r(10)),
    CountryEntry("290", "SH", "Saint Helena", "🇸🇭", _r(7, 8)),
    CountryEntry("291", "ER", "Eritrea", "🇪🇷", _r(10)),
    CountryEntry("297", "AW", "Aruba", "🇦🇼", _r(10)),
    CountryEntry("298", "FO", "Faroe Islands", "🇫🇴", _r(9)),
    CountryEntry("299", "GL", "Greenland", "🇬🇱", _r(9)),

    # --- 3-digit codes — Europe ---
    CountryEntry("350", "GI", "Gibraltar", "🇬🇮", _r(11)),
    CountryEntry("351", "PT", "Portugal", "🇵🇹", _r(12)),
    CountryEntry("352", "LU", "Luxembourg", "🇱🇺", _r(12)),
    CountryEntry("353", "IE", "Ireland", "🇮🇪", _r(12)),
    CountryEntry("354", "IS", "Iceland", "🇮🇸", _r(10)),
    CountryEntry("355", "AL", "Albania", "🇦🇱", _r(12)),
    CountryEntry("356", "MT", "Malta", "🇲🇹", _r(11)),
    CountryEntry("357", "CY", "Cyprus", "🇨🇾", _r(11)),
    CountryEntry("358", "FI", "Finland", "🇫🇮", _r(12, 13)),
    CountryEntry("359", "BG", "Bulgaria", "🇧🇬", _r(12)),
    CountryEntry("370", "LT", "Lithuania", "🇱🇹", _r(11)),
    CountryEntry("371", "LV", "Latvia", "🇱🇻", _r(11)),
    CountryEntry("372", "EE", "Estonia", "🇪🇪", _r(10, 11)),
    CountryEntry("373", "MD", "Moldova", "🇲🇩", _r(11)),
    CountryEntry("374", "AM", "Armenia", "🇦🇲", _r(11)),
    CountryEntry("375", "BY", "Belarus", "🇧🇾", _r(12)),
    CountryEntry("376", "AD", "Andorra", "🇦🇩", _r(9, 10)),
    CountryEntry("377", "MC", "Monaco", "🇲🇨", _r(11, 12)),
    CountryEntry("378", "SM", "San Marino", "🇸🇲", _r(11, 13)),
    CountryEntry("379", "VA", "Vatican City", "🇻🇦", _r(12)),
    CountryEntry("380", "UA", "Ukraine", "🇺🇦", _r(12)),
    CountryEntry("381", "RS", "Serbia", "🇷🇸", _r(11, 12)),
    CountryEntry("382", "ME", "Montenegro", "🇲🇪", _r(11)),
    CountryEntry("383", "XK", "Kosovo", "🇽🇰", _r(11)),
    CountryEntry("385", "HR", "Croatia", "🇭🇷", _r(11, 12)),
    CountryEntry("386", "SI", "Slovenia", "🇸🇮", _r(11)),
    CountryEntry("387", "BA", "Bosnia and Herzegovina", "🇧🇦", _r(11, 12)),
    CountryEntry("389", "MK", "North Macedonia", "🇲🇰", _r(11), ("Macedonia",)),
    CountryEntry("420", "CZ", "Czech Republic", "🇨🇿", _r(12), ("Czechia",)),
    CountryEntry("421", "SK", "Slovakia", "🇸🇰", _r(12)),
    CountryEntry("423", "LI", "Liechtenstein", "🇱🇮", _r(10, 12)),

    # --- 3-digit codes — Americas ---
    CountryEntry("500", "FK", "Falkland Islands", "🇫🇰", _r(8)),
    CountryEntry("501", "BZ", "Belize", "🇧🇿", _r(10)),
    CountryEntry("502", "GT", "Guatemala", "🇬🇹", _r(11)),
    CountryEntry("503", "SV", "El Salvador", "🇸🇻", _r(11)),
    CountryEntry("504", "HN", "Honduras", "🇭🇳", _r(11)),
    CountryEntry("505", "NI", "Nicaragua", "🇳🇮", _r(11)),
    CountryEntry("506", "CR", "Costa Rica", "🇨🇷", _r(11)),
    CountryEntry("507", "PA", "Panama", "🇵🇦", _r(11)),
    CountryEntry("508", "PM", "Saint Pierre and Miquelon", "🇵🇲", _r(9)),
    CountryEntry("509", "HT", "Haiti", "🇭🇹", _r(11)),
    CountryEntry("590", "GP", "Guadeloupe", "🇬🇵", _r(12)),
    CountryEntry("591", "BO", "Bolivia", "🇧🇴", _r(11)),
    CountryEntry("592", "GY", "Guyana", "🇬🇾", _r(10)),
    CountryEntry("593", "EC", "Ecuador", "🇪🇨", _r(12)),
    CountryEntry("594", "GF", "French Guiana", "🇬🇫", _r(12)),
    CountryEntry("595", "PY", "Paraguay", "🇵🇾", _r(12)),
    CountryEntry("596", "MQ", "Martinique", "🇲🇶", _r(12)),
    CountryEntry("597", "SR", "Suriname", "🇸🇷", _r(10)),
    CountryEntry("598", "UY", "Uruguay", "🇺🇾", _r(11)),
    CountryEntry("599", "CW", "Curacao", "🇨🇼", _r(10, 11), ("Curaçao",)),

    # --- 3-digit codes — Oceania & SE Asia ---
    CountryEntry("670", "TL", "Timor-Leste", "🇹🇱", _r(11), ("East Timor",)),
    CountryEntry("672", "NF", "Norfolk Island", "🇳🇫", _r(9)),
    CountryEntry("673", "BN", "Brunei", "🇧🇳", _r(10), ("Brunei Darussalam",)),
    CountryEntry("674", "NR", "Nauru", "🇳🇷", _r(10)),
    CountryEntry("675", "PG", "Papua New Guinea", "🇵🇬", _r(11)),
    CountryEntry("676", "TO", "Tonga", "🇹🇴", _r(10)),
    CountryEntry("677", "SB", "Solomon Islands", "🇸🇧", _r(10)),
    CountryEntry("678", "VU", "Vanuatu", "🇻🇺", _r(10)),
    CountryEntry("679", "FJ", "Fiji", "🇫🇯", _r(10)),
    CountryEntry("680", "PW", "Palau", "🇵🇼", _r(10)),
    CountryEntry("681", "WF", "Wallis and Futuna", "🇼🇫", _r(9)),
    CountryEntry("682", "CK", "Cook Islands", "🇨🇰", _r(8)),
    CountryEntry("683", "NU", "Niue", "🇳🇺", _r(7)),
    CountryEntry("685", "WS", "Samoa", "🇼🇸", _r(10)),
    CountryEntry("686", "KI", "Kiribati", "🇰🇮", _r(11)),
    CountryEntry("687", "NC", "New Caledonia", "🇳🇨", _r(9)),
    CountryEntry("688", "TV", "Tuvalu", "🇹🇻", _r(9)),
    CountryEntry("689", "PF", "French Polynesia", "🇵🇫", _r(11)),
    CountryEntry("690", "TK", "Tokelau", "🇹🇰", _r(7)),
    CountryEntry("691", "FM", "Micronesia", "🇫🇲", _r(10)),
    CountryEntry("692", "MH", "Marshall Islands", "🇲🇭", _r(10)),

    # --- 4-digit NANP Caribbean / Territories ---
    CountryEntry("1242", "BS", "Bahamas", "🇧🇸", _r(11), ("The Bahamas",)),
    CountryEntry("1246", "BB", "Barbados", "🇧🇧", _r(11)),
    CountryEntry("1264", "AI", "Anguilla", "🇦🇮", _r(11)),
    CountryEntry("1268", "AG", "Antigua and Barbuda", "🇦🇬", _r(11)),
    CountryEntry("1284", "VG", "British Virgin Islands", "🇻🇬", _r(11)),
    CountryEntry("1340", "VI", "U.S. Virgin Islands", "🇻🇮", _r(11)),
    CountryEntry("1345", "KY", "Cayman Islands", "🇰🇾", _r(11)),
    CountryEntry("1441", "BM", "Bermuda", "🇧🇲", _r(11)),
    CountryEntry("1473", "GD", "Grenada", "🇬🇩", _r(11)),
    CountryEntry("1649", "TC", "Turks and Caicos", "🇹🇨", _r(11)),
    CountryEntry("1664", "MS", "Montserrat", "🇲🇸", _r(11)),
    CountryEntry("1670", "MP", "Northern Mariana Islands", "🇲🇵", _r(11)),
    CountryEntry("1671", "GU", "Guam", "🇬🇺", _r(11)),
    CountryEntry("1684", "AS", "American Samoa", "🇦🇸", _r(11)),
    CountryEntry("1721", "SX", "Sint Maarten", "🇸🇽", _r(11)),
    CountryEntry("1758", "LC", "Saint Lucia", "🇱🇨", _r(11)),
    CountryEntry("1767", "DM", "Dominica", "🇩🇲", _r(11)),
    CountryEntry("1784", "VC", "Saint Vincent and the Grenadines", "🇻🇨", _r(11)),
    CountryEntry("1787", "PR", "Puerto Rico", "🇵🇷", _r(11)),
    CountryEntry("1809", "DO", "Dominican Republic", "🇩🇴", _r(11)),
    CountryEntry("1829", "DO", "Dominican Republic", "🇩🇴", _r(11)),
    CountryEntry("1849", "DO", "Dominican Republic", "🇩🇴", _r(11)),
    CountryEntry("1868", "TT", "Trinidad and Tobago", "🇹🇹", _r(11)),
    CountryEntry("1869", "KN", "Saint Kitts and Nevis", "🇰🇳", _r(11)),
    CountryEntry("1876", "JM", "Jamaica", "🇯🇲", _r(11)),
    CountryEntry("1939", "PR", "Puerto Rico", "🇵🇷", _r(11)),
)


def build_country_maps() -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """
    Generate 3 compact embedded lookup dictionaries from COUNTRIES:
      1. prefix_map:           calling_code -> "🇦🇪 United Arab Emirates (+971)"
      2. valid_prefix_lengths: "{calling_code}_{total_e164_len}" -> "1"
      3. country_name_to_code: lowercase & original country name / alias / ISO-2 -> base calling code
    """
    prefix_map: dict[str, str] = {}
    valid_prefix_lengths: dict[str, str] = {}
    name_to_code: dict[str, str] = {}

    for c in COUNTRIES:
        prefix_map[c.code] = c.display_label
        for total_len in c.e164_lengths:
            valid_prefix_lengths[f"{c.code}_{total_len}"] = "1"

        base_code = (
            "7" if c.code in ("76", "77")
            else ("1" if len(c.code) == 4 and c.code.startswith("1") else c.code)
        )
        for label in (c.name, c.iso2, *c.aliases):
            low = label.strip().lower()
            if low and low not in name_to_code:
                name_to_code[low] = base_code
            orig = label.strip()
            if orig and orig not in name_to_code:
                name_to_code[orig] = base_code

    return prefix_map, valid_prefix_lengths, name_to_code


# Shared regex patterns (used identically in Shortcut actions & Python simulator tests)
_BIDI = "\u200e\u200f\u202a-\u202e"
_DIGITS_ALL = "0-9\u0660-\u0669\u06f0-\u06f9"
CLIPBOARD_PHONE_REGEX = (
    rf"^\s*[{_BIDI}]*\+?[{_BIDI}\s\(]*[{_DIGITS_ALL}][{_DIGITS_ALL}\s\-\(\)\.{_BIDI}]{{6,24}}\s*$"
)
EXPLICIT_INTL_REGEX = rf"^[\s{_BIDI}]*(\+|00)"
TRIM_WHITESPACE_REGEX = r"^\s+|\s+$"
NON_DIGITS_REGEX = r"[^0-9]"
DOUBLE_ZERO_REGEX = r"^00"
SINGLE_ZERO_MATCH_REGEX = r"^0[0-9]+"
LEADING_ZEROS_REGEX = r"^0+"
VALID_E164_REGEX = r"^[0-9]{7,15}$"

ARABIC_PERSIAN_DIGIT_MAP: tuple[tuple[str, str], ...] = (
    ("[\u0660\u06f0]", "0"),
    ("[\u0661\u06f1]", "1"),
    ("[\u0662\u06f2]", "2"),
    ("[\u0663\u06f3]", "3"),
    ("[\u0664\u06f4]", "4"),
    ("[\u0665\u06f5]", "5"),
    ("[\u0666\u06f6]", "6"),
    ("[\u0667\u06f7]", "7"),
    ("[\u0668\u06f8]", "8"),
    ("[\u0669\u06f9]", "9"),
)

# Apple Shortcuts WFCondition integer codes (zero numeric conditions used!)
COND_EQUALS = 4
COND_HAS_ANY_VALUE = 100
COND_NO_VALUE = 101


# ---------------------------------------------------------------------------
# Low-Level Apple Shortcuts Serialization Helpers
# ---------------------------------------------------------------------------
def new_uuid() -> str:
    return str(uuid.uuid4()).upper()


def utf16_len(text: str) -> int:
    """Return length in UTF-16 code units (NSString / NSRange indexing)."""
    return len(text.encode("utf-16-le")) // 2


def var_ref(name: str) -> dict[str, Any]:
    return {"Type": "Variable", "VariableName": name}


def output_ref(output_uuid: str, output_name: str) -> dict[str, Any]:
    return {
        "Type": "ActionOutput",
        "OutputUUID": output_uuid,
        "OutputName": output_name,
    }


def extension_input_ref() -> dict[str, Any]:
    return {"Type": "ExtensionInput"}


def token_attachment(ref: dict[str, Any]) -> dict[str, Any]:
    return {
        "WFSerializationType": "WFTextTokenAttachment",
        "Value": ref,
    }


def token_string(parts: list[str | dict[str, Any]]) -> dict[str, Any]:
    """Build a WFTextTokenString with exact UTF-16 NSRange indices."""
    rendered_chunks: list[str] = []
    attachments: dict[str, dict[str, Any]] = {}
    cursor_utf16 = 0

    for part in parts:
        if isinstance(part, str):
            rendered_chunks.append(part)
            cursor_utf16 += utf16_len(part)
        elif isinstance(part, dict):
            rendered_chunks.append("\ufffc")
            attachments[f"{{{cursor_utf16}, 1}}"] = part
            cursor_utf16 += 1
        else:
            raise TypeError(f"Unsupported token_string part: {type(part)}")

    return {
        "WFSerializationType": "WFTextTokenString",
        "Value": {
            "string": "".join(rendered_chunks),
            "attachmentsByRange": attachments,
        },
    }


def dict_field_value(entries: list[tuple[str, str | list[str | dict[str, Any]]]]) -> dict[str, Any]:
    items = []
    for key, val in entries:
        val_obj = token_string(val) if isinstance(val, list) else token_string([val])
        items.append({
            "WFItemType": 0,
            "WFKey": token_string([key]),
            "WFValue": val_obj,
        })
    return {
        "WFSerializationType": "WFDictionaryFieldValue",
        "Value": {"WFDictionaryFieldValueItems": items},
    }


# ---------------------------------------------------------------------------
# High-Level Action Builder
# ---------------------------------------------------------------------------
class ShortcutBuilder:
    def __init__(self) -> None:
        self.actions: list[dict[str, Any]] = []

    def add(self, identifier: str, params: dict[str, Any] | None = None, output_name: str | None = None) -> str:
        uid = new_uuid()
        p = dict(params) if params else {}
        if output_name is not None:
            p["UUID"] = uid
            p["CustomOutputName"] = output_name
        self.actions.append({
            "WFWorkflowActionIdentifier": identifier,
            "WFWorkflowActionParameters": p,
        })
        return uid

    def comment(self, text: str) -> None:
        self.add("is.workflow.actions.comment", {"WFCommentActionText": text})

    def text(self, parts: str | list[str | dict[str, Any]], output_name: str = "Text") -> dict[str, Any]:
        val = parts if isinstance(parts, str) else token_string(parts)
        uid = self.add("is.workflow.actions.gettext", {"WFTextActionText": val}, output_name=output_name)
        return output_ref(uid, output_name)

    def set_variable(self, var_name: str, input_ref: dict[str, Any]) -> None:
        self.add(
            "is.workflow.actions.setvariable",
            {"WFVariableName": var_name, "WFInput": token_attachment(input_ref)},
        )

    def set_text_var(self, var_name: str, parts: str | list[str | dict[str, Any]]) -> None:
        ref = self.text(parts, output_name=f"{var_name}Text")
        self.set_variable(var_name, ref)

    def detect_dictionary(self, input_ref: dict[str, Any], output_name: str = "Dictionary") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.detect.dictionary",
            {"WFInput": token_attachment(input_ref)},
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_dict_value(
        self,
        dict_ref: dict[str, Any],
        key: str | list[str | dict[str, Any]],
        output_name: str = "Dictionary Value",
    ) -> dict[str, Any]:
        key_val = key if isinstance(key, str) else token_string(key)
        uid = self.add(
            "is.workflow.actions.getvalueforkey",
            {
                "WFInput": token_attachment(dict_ref),
                "WFDictionaryKey": key_val,
                "WFGetDictionaryValueType": "Value",
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def detect_phone_numbers(self, input_ref: dict[str, Any], output_name: str = "Phone Numbers") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.detect.phonenumber",
            {"WFInput": token_attachment(input_ref)},
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_list_item(
        self,
        input_ref: dict[str, Any],
        specifier: str = "First Item",
        index: int | None = None,
        output_name: str = "Item from List",
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "WFInput": token_attachment(input_ref),
            "WFItemSpecifier": specifier,
        }
        if index is not None:
            params["WFItemIndex"] = str(index)
        uid = self.add("is.workflow.actions.getitemfromlist", params, output_name=output_name)
        return output_ref(uid, output_name)

    def choose_from_list(
        self,
        input_ref: dict[str, Any],
        prompt: str,
        output_name: str = "Chosen Item",
    ) -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.choosefromlist",
            {
                "WFInput": token_attachment(input_ref),
                "WFChooseFromListActionPrompt": prompt,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_clipboard(self, output_name: str = "Clipboard") -> dict[str, Any]:
        uid = self.add("is.workflow.actions.getclipboard", {}, output_name=output_name)
        return output_ref(uid, output_name)

    def set_clipboard(self, input_ref: dict[str, Any]) -> None:
        self.add("is.workflow.actions.setclipboard", {"WFInput": token_attachment(input_ref)})

    def ask_input(
        self,
        prompt: str | list[str | dict[str, Any]],
        default_parts: list[str | dict[str, Any]] | str = "",
        input_type: str = "Text",
        output_name: str = "Provided Input",
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "WFAskActionPrompt": prompt if isinstance(prompt, str) else token_string(prompt),
            "WFInputType": input_type,
        }
        if default_parts:
            params["WFAskActionDefaultAnswer"] = (
                default_parts if isinstance(default_parts, str) else token_string(default_parts)
            )
        uid = self.add("is.workflow.actions.ask", params, output_name=output_name)
        return output_ref(uid, output_name)

    def replace_text(
        self,
        input_ref: dict[str, Any],
        find: str | list[str | dict[str, Any]],
        replace: str,
        regex: bool = True,
        case_sensitive: bool = False,
        output_name: str = "Updated Text",
    ) -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.text.replace",
            {
                "WFInput": token_string([input_ref]),
                "WFReplaceTextFind": find if isinstance(find, str) else token_string(find),
                "WFReplaceTextReplace": replace,
                "WFReplaceTextRegularExpression": regex,
                "WFReplaceTextCaseSensitive": case_sensitive,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def match_text(
        self,
        input_ref: dict[str, Any],
        pattern: str,
        case_sensitive: bool = False,
        output_name: str = "Matches",
    ) -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.text.match",
            {
                "text": token_string([input_ref]),
                "WFMatchTextPattern": pattern,
                "WFMatchTextCaseSensitive": case_sensitive,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def change_case(self, input_ref: dict[str, Any], case_type: str = "lowercase", output_name: str = "Changed Text") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.text.changecase",
            {
                "text": token_string([input_ref]),
                "WFCaseType": case_type,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def count_characters(self, input_ref: dict[str, Any], output_name: str = "Count") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.count",
            {"Input": token_attachment(input_ref), "WFCountType": "Characters"},
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def url_encode(self, input_ref: dict[str, Any], output_name: str = "URL Encoded Text") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.urlencode",
            {"WFInput": token_string([input_ref]), "WFEncodeMode": "Encode"},
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_current_location(self, accuracy: str = "Three Kilometers", output_name: str = "Current Location") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.getcurrentlocation",
            {"Accuracy": accuracy},
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_location_detail(
        self,
        location_ref: dict[str, Any],
        prop: str = "Country",
        output_name: str = "Location Country",
    ) -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.properties.locations",
            {
                "WFInput": token_attachment(location_ref),
                "WFContentItemPropertyName": prop,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def get_external_ip(self, output_name: str = "External IP") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.getipaddress",
            {
                "WFIPAddressSourceOption": "External",
                "WFIPAddressTypeOption": "IPv4",
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def current_date_short(self, output_name: str = "TodayDate") -> dict[str, Any]:
        date_uid = self.add(
            "is.workflow.actions.date",
            {"WFDateActionMode": "Current Date"},
            output_name="CurrentDateRaw",
        )
        fmt_uid = self.add(
            "is.workflow.actions.format.date",
            {
                "WFDate": token_string([output_ref(date_uid, "CurrentDateRaw")]),
                "WFDateFormatStyle": "Short",
                "WFTimeFormatStyle": "None",
            },
            output_name=output_name,
        )
        return output_ref(fmt_uid, output_name)

    def get_file_silent(self, rel_path: str, output_name: str = "CachedFile") -> dict[str, Any]:
        uid = self.add(
            "is.workflow.actions.documentpicker.open",
            {
                "WFGetFilePath": rel_path,
                "WFFileErrorIfNotFound": False,
                "WFShowFilePicker": False,
            },
            output_name=output_name,
        )
        return output_ref(uid, output_name)

    def save_file_silent(self, input_ref: dict[str, Any], rel_path: str) -> None:
        self.add(
            "is.workflow.actions.documentpicker.save",
            {
                "WFInput": token_attachment(input_ref),
                "WFAskWhereToSave": False,
                "WFFileDestinationPath": rel_path,
                "WFSaveFileOverwrite": True,
            },
        )

    def download_url(
        self,
        url_parts: list[str | dict[str, Any]],
        method: str = "GET",
        headers: list[tuple[str, str | list[str | dict[str, Any]]]] | None = None,
        output_name: str = "Contents of URL",
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "WFURL": token_string(url_parts),
            "WFHTTPMethod": method,
            "ShowHeaders": bool(headers),
        }
        if headers:
            params["WFHTTPHeaders"] = dict_field_value(headers)
        uid = self.add("is.workflow.actions.downloadurl", params, output_name=output_name)
        return output_ref(uid, output_name)

    def open_url(self, url_parts: list[str | dict[str, Any]]) -> None:
        url_uid = self.add(
            "is.workflow.actions.url",
            {"WFURLActionURL": token_string(url_parts)},
            output_name="TargetURL",
        )
        self.add(
            "is.workflow.actions.openurl",
            {"WFInput": token_attachment(output_ref(url_uid, "TargetURL"))},
        )

    def alert(
        self,
        title: str | list[str | dict[str, Any]],
        message: str | list[str | dict[str, Any]],
        show_cancel: bool = False,
    ) -> None:
        self.add(
            "is.workflow.actions.alert",
            {
                "WFAlertActionTitle": title if isinstance(title, str) else token_string(title),
                "WFAlertActionMessage": message if isinstance(message, str) else token_string(message),
                "WFAlertActionCancelButtonShown": show_cancel,
            },
        )

    def notification(
        self,
        title: str | list[str | dict[str, Any]],
        body: str | list[str | dict[str, Any]],
        sound: bool = False,
    ) -> None:
        self.add(
            "is.workflow.actions.notification",
            {
                "WFNotificationActionTitle": title if isinstance(title, str) else token_string(title),
                "WFNotificationActionBody": body if isinstance(body, str) else token_string(body),
                "WFNotificationActionSound": sound,
            },
        )

    def save_contact_vcard(self) -> None:
        """Build a standards-compliant vCard 3.0 (.vcf) and open iOS native Contact Quick Look."""
        contact_name = self.ask_input(
            prompt=["Enter name for ", var_ref("FormattedDisplay"), ":"],
            default_parts="",
            input_type="Text",
            output_name="ContactName",
        )
        vcard_ref = self.text(
            [
                "BEGIN:VCARD\nVERSION:3.0\nFN:",
                contact_name,
                "\nTEL;TYPE=CELL:+",
                var_ref("CleanNumber"),
                "\nNOTE:",
                var_ref("CountryInfo"),
                " (",
                var_ref("ResolutionNote"),
                ")\nEND:VCARD",
            ],
            output_name="ContactVCardText",
        )
        vcf_file = self.add(
            "is.workflow.actions.setitemname",
            {
                "WFInput": token_attachment(vcard_ref),
                "WFName": "WhatsApp_Contact.vcf",
                "WFDontIncludeFileExtension": True,
            },
            output_name="ContactVCF",
        )
        self.add(
            "is.workflow.actions.previewdocument",
            {"WFInput": token_attachment(output_ref(vcf_file, "ContactVCF"))},
        )

    def stop_shortcut(self) -> None:
        self.add("is.workflow.actions.exit", {})

    # --- Control Flow: If / Otherwise / End If ---
    def if_start(
        self,
        input_ref: dict[str, Any],
        condition: int,
        compare_str: str | list[str | dict[str, Any]] | None = None,
    ) -> str:
        group_id = new_uuid()
        params: dict[str, Any] = {
            "GroupingIdentifier": group_id,
            "WFControlFlowMode": 0,
            "WFCondition": condition,
            "WFInput": {
                "Type": "Variable",
                "Variable": token_attachment(input_ref),
            },
        }
        if compare_str is not None:
            params["WFConditionalActionString"] = (
                compare_str if isinstance(compare_str, str) else token_string(compare_str)
            )
        self.add("is.workflow.actions.conditional", params)
        return group_id

    def if_else(self, group_id: str) -> None:
        self.add(
            "is.workflow.actions.conditional",
            {"GroupingIdentifier": group_id, "WFControlFlowMode": 1},
        )

    def if_end(self, group_id: str) -> None:
        self.add(
            "is.workflow.actions.conditional",
            {"GroupingIdentifier": group_id, "WFControlFlowMode": 2},
        )

    # --- Control Flow: Choose from Menu ---
    def menu_start(self, prompt: str | list[str | dict[str, Any]], items: list[str]) -> str:
        group_id = new_uuid()
        self.add(
            "is.workflow.actions.choosefrommenu",
            {
                "GroupingIdentifier": group_id,
                "WFControlFlowMode": 0,
                "WFMenuPrompt": prompt if isinstance(prompt, str) else token_string(prompt),
                "WFMenuItems": items,
            },
        )
        return group_id

    def menu_case(self, group_id: str, title: str) -> None:
        self.add(
            "is.workflow.actions.choosefrommenu",
            {"GroupingIdentifier": group_id, "WFControlFlowMode": 1, "WFMenuItemTitle": title},
        )

    def menu_end(self, group_id: str) -> None:
        self.add(
            "is.workflow.actions.choosefrommenu",
            {"GroupingIdentifier": group_id, "WFControlFlowMode": 2},
        )


# ---------------------------------------------------------------------------
# Modular Workflow Stage Builders (100% Free, Zero-Config, Zero API Keys)
# ---------------------------------------------------------------------------
def add_header_comment(sb: ShortcutBuilder, version: str) -> None:
    sb.comment(
        f"WhatsApp Smart Lookup & Launcher v{version} — 100% Free & Zero-Config\n"
        "-----------------------------------------------------------------------\n"
        "• No API keys, no subscriptions, and no default country setup required.\n"
        "• Automatically detects your country code for local numbers.\n"
        "• Validates per-country E.164 digit length offline to catch typos.\n"
        "• Built-in GitHub self-updater (silent once-per-day check + manual button).\n"
        "• Lets you choose WhatsApp Business or Normal WhatsApp for Chat or Call."
    )


def _add_remote_update_check_body(sb: ShortcutBuilder, version: str, interactive: bool) -> None:
    """
    Fetch version.json from GitHub CDN (raw.githubusercontent.com — no 60/hr API rate limit),
    validate SemVer & trusted GitHub download URL, and prompt for 1-tap Replace if newer.
    """
    tag = "ManualUpd" if interactive else "AutoUpd"
    manifest_raw = sb.download_url(
        url_parts=[VERSION_MANIFEST_URL],
        method="GET",
        headers=[("Accept", "application/json")],
        output_name=f"{tag}ManifestRaw",
    )
    manifest_dict = sb.detect_dictionary(manifest_raw, output_name=f"{tag}ManifestDict")
    rem_ver = sb.get_dict_value(manifest_dict, "version", output_name=f"{tag}RemoteVersion")
    rem_notes = sb.get_dict_value(manifest_dict, "notes", output_name=f"{tag}RemoteNotes")
    rem_url = sb.get_dict_value(manifest_dict, "download_url", output_name=f"{tag}RemoteURL")

    # Guard against captive-portal HTML or untrusted redirect URLs
    ver_ok = sb.match_text(rem_ver, SEMVER_REGEX, output_name=f"{tag}SemVerOK")
    url_ok = sb.match_text(rem_url, TRUSTED_DOWNLOAD_URL_REGEX, output_name=f"{tag}TrustedURLOK")

    g_vok = sb.if_start(ver_ok, COND_HAS_ANY_VALUE)
    g_uok = sb.if_start(url_ok, COND_HAS_ANY_VALUE)
    g_same = sb.if_start(rem_ver, COND_EQUALS, compare_str=version)
    if interactive:
        sb.alert(
            title="✅ You're Up to Date!",
            message=f"WhatsApp Smart Lookup v{version} is the latest version.",
            show_cancel=False,
        )
        sb.stop_shortcut()
    sb.if_else(g_same)
    m_upd = sb.menu_start(
        prompt=[
            f"🚀 Update Available!\nInstalled: v{version} → Latest: v",
            rem_ver,
            "\n\nWhat's New:\n",
            rem_notes,
            "\n\nTap 'Install Update' then choose 'Replace' in Shortcuts.",
        ],
        items=[
            "⬇️ Install Update (Tap 'Replace')",
            "⏭️ Later",
        ],
    )
    sb.menu_case(m_upd, "⬇️ Install Update (Tap 'Replace')")
    sb.open_url([rem_url])
    sb.stop_shortcut()
    sb.menu_case(m_upd, "⏭️ Later")
    if interactive:
        sb.stop_shortcut()
    sb.menu_end(m_upd)
    sb.if_end(g_same)

    if interactive:
        sb.if_else(g_uok)
        sb.alert(
            title="⚠️ Update Check Failed",
            message=f"Received an invalid download link from GitHub.\nCurrent version: v{version}",
            show_cancel=False,
        )
        sb.stop_shortcut()
    sb.if_end(g_uok)

    if interactive:
        sb.if_else(g_vok)
        sb.alert(
            title="⚠️ Update Check Failed",
            message=f"Could not read release info from GitHub right now.\nCurrent version: v{version}",
            show_cancel=False,
        )
        sb.stop_shortcut()
    sb.if_end(g_vok)


def add_auto_daily_update_stage(sb: ShortcutBuilder, version: str) -> None:
    sb.comment(
        "Stage 0: Silent once-per-day GitHub update check (0ms skip if already checked today or offline)."
    )
    today_ref = sb.current_date_short(output_name="TodayShortDate")
    sb.set_variable("TodayShortDate", today_ref)

    last_file = sb.get_file_silent(UPDATE_CACHE_PATH, output_name="LastUpdateCheckFile")
    last_text = sb.text([last_file], output_name="LastUpdateCheckDate")

    g_checked = sb.if_start(last_text, COND_EQUALS, compare_str=[var_ref("TodayShortDate")])
    # Already checked today -> 0ms skip!
    sb.if_else(g_checked)
    ext_ip = sb.get_external_ip(output_name="ExternalIPForUpdate")
    g_online = sb.if_start(ext_ip, COND_HAS_ANY_VALUE)
    today_file_text = sb.text([var_ref("TodayShortDate")], output_name="TodayDateToSave")
    sb.save_file_silent(today_file_text, UPDATE_CACHE_PATH)
    _add_remote_update_check_body(sb, version=version, interactive=False)
    sb.if_end(g_online)
    sb.if_end(g_checked)


def add_smart_input_stage(sb: ShortcutBuilder) -> None:
    sb.comment("Stage 1: Extract phone numbers cleanly from Share Sheet or Clipboard (NSDataDetector), then prompt.")
    g_ext = sb.if_start(extension_input_ref(), COND_HAS_ANY_VALUE)
    shared_phones = sb.detect_phone_numbers(extension_input_ref(), output_name="SharedPhones")
    g_sp = sb.if_start(shared_phones, COND_HAS_ANY_VALUE)
    second_shared = sb.get_list_item(shared_phones, specifier="Item At Index", index=2, output_name="SecondSharedPhone")
    g_multi = sb.if_start(second_shared, COND_HAS_ANY_VALUE)
    picked_shared = sb.choose_from_list(shared_phones, prompt="Multiple numbers found — pick one:", output_name="PickedSharedPhone")
    sb.set_variable("RawInput", picked_shared)
    sb.if_else(g_multi)
    first_shared = sb.get_list_item(shared_phones, specifier="First Item", output_name="FirstSharedPhone")
    sb.set_variable("RawInput", first_shared)
    sb.if_end(g_multi)
    sb.if_else(g_sp)
    sb.set_variable("RawInput", extension_input_ref())
    sb.if_end(g_sp)

    sb.if_else(g_ext)
    clip_ref = sb.get_clipboard(output_name="ClipboardContent")
    clip_phones = sb.detect_phone_numbers(clip_ref, output_name="ClipboardPhones")
    g_cp = sb.if_start(clip_phones, COND_HAS_ANY_VALUE)
    first_clip = sb.get_list_item(clip_phones, specifier="First Item", output_name="FirstClipPhone")
    sb.set_variable("PrefillNumber", first_clip)
    sb.if_else(g_cp)
    clip_rx = sb.match_text(clip_ref, CLIPBOARD_PHONE_REGEX, output_name="ClipboardRegexPhone")
    g_crx = sb.if_start(clip_rx, COND_HAS_ANY_VALUE)
    sb.set_variable("PrefillNumber", clip_rx)
    sb.if_else(g_crx)
    sb.set_text_var("PrefillNumber", "")
    sb.if_end(g_crx)
    sb.if_end(g_cp)

    asked = sb.ask_input(
        prompt="📱 Enter phone number (local or international):",
        default_parts=[var_ref("PrefillNumber")],
        input_type="Text",
        output_name="UserPhoneInput",
    )
    sb.set_variable("RawInput", asked)
    sb.if_end(g_ext)

    trimmed = sb.replace_text(var_ref("RawInput"), TRIM_WHITESPACE_REGEX, "", regex=True, output_name="TrimmedInput")
    sb.set_variable("RawInput", trimmed)
    g_empty = sb.if_start(var_ref("RawInput"), COND_NO_VALUE)
    sb.stop_shortcut()
    sb.if_end(g_empty)


def add_embedded_maps_stage(sb: ShortcutBuilder) -> None:
    sb.comment("Load embedded offline ITU-T E.164 country maps (Prefix -> Label, Prefix_Length -> Valid, CountryName -> Code).")
    prefix_map, valid_lengths, name_to_code = build_country_maps()

    p_json = sb.text(json.dumps(prefix_map, ensure_ascii=False, separators=(",", ":")), output_name="PrefixMapJSON")
    sb.set_variable("CountryPrefixMap", sb.detect_dictionary(p_json, output_name="CountryPrefixMap"))

    l_json = sb.text(json.dumps(valid_lengths, ensure_ascii=False, separators=(",", ":")), output_name="ValidLengthsJSON")
    sb.set_variable("ValidPrefixLengths", sb.detect_dictionary(l_json, output_name="ValidPrefixLengths"))

    n_json = sb.text(json.dumps(name_to_code, ensure_ascii=False, separators=(",", ":")), output_name="NameToCodeJSON")
    sb.set_variable("CountryNameToCode", sb.detect_dictionary(n_json, output_name="CountryNameToCode"))


def add_numeral_and_classify_stage(sb: ShortcutBuilder) -> None:
    sb.comment("Stage 2: Normalize Arabic/Persian numerals, detect explicit +/00, and classify local vs. international.")
    cur_ref: dict[str, Any] = var_ref("RawInput")
    for idx, (pattern, ascii_digit) in enumerate(ARABIC_PERSIAN_DIGIT_MAP):
        cur_ref = sb.replace_text(cur_ref, pattern, ascii_digit, regex=True, output_name=f"NormDigit{idx}")
    sb.set_variable("NormalizedRaw", cur_ref)

    explicit_match = sb.match_text(var_ref("NormalizedRaw"), EXPLICIT_INTL_REGEX, output_name="ExplicitIntlMatch")
    g_expl = sb.if_start(explicit_match, COND_HAS_ANY_VALUE)
    sb.set_text_var("HasExplicitIntl", "yes")
    sb.if_else(g_expl)
    sb.set_text_var("HasExplicitIntl", "no")
    sb.if_end(g_expl)

    digits_ref = sb.replace_text(var_ref("NormalizedRaw"), NON_DIGITS_REGEX, "", regex=True, output_name="DigitsOnly")
    sb.set_variable("DigitsOnly", digits_ref)

    g_nodigits = sb.if_start(var_ref("DigitsOnly"), COND_NO_VALUE)
    sb.alert(
        title="❌ Invalid Phone Number",
        message=["No phone digits found in: ", var_ref("RawInput")],
        show_cancel=False,
    )
    sb.stop_shortcut()
    sb.if_end(g_nodigits)

    sb.set_text_var("NeedsAutoCountry", "no")
    sb.set_text_var("LocalSubscriber", "")
    sb.set_text_var("CleanNumber", "")
    sb.set_text_var("ResolutionNote", "Detected from international number")

    g_is_expl = sb.if_start(var_ref("HasExplicitIntl"), COND_EQUALS, compare_str="yes")
    stripped_00 = sb.replace_text(var_ref("DigitsOnly"), DOUBLE_ZERO_REGEX, "", regex=True, output_name="Stripped00")
    sb.set_variable("CleanNumber", stripped_00)

    sb.if_else(g_is_expl)
    trunk_match = sb.match_text(var_ref("DigitsOnly"), SINGLE_ZERO_MATCH_REGEX, output_name="TrunkZeroMatch")
    g_trunk = sb.if_start(trunk_match, COND_HAS_ANY_VALUE)
    local_body = sb.replace_text(var_ref("DigitsOnly"), LEADING_ZEROS_REGEX, "", regex=True, output_name="LocalBody")
    sb.set_variable("LocalSubscriber", local_body)
    sb.set_text_var("NeedsAutoCountry", "yes")

    sb.if_else(g_trunk)
    bare_len = sb.count_characters(var_ref("DigitsOnly"), output_name="BareDigitCount")
    sb.set_variable("BareDigitCount", bare_len)
    sb.set_text_var("BareIsValidIntl", "")

    for plen in (4, 3, 2, 1):
        g_check_p = sb.if_start(var_ref("BareIsValidIntl"), COND_NO_VALUE)
        pm = sb.match_text(var_ref("DigitsOnly"), f"^[0-9]{{{plen}}}", output_name=f"BarePrefix{plen}")
        valid_hit = sb.get_dict_value(
            var_ref("ValidPrefixLengths"),
            [pm, "_", var_ref("BareDigitCount")],
            output_name=f"BareValidHit{plen}",
        )
        g_hit = sb.if_start(valid_hit, COND_HAS_ANY_VALUE)
        sb.set_text_var("BareIsValidIntl", "yes")
        sb.if_end(g_hit)
        sb.if_end(g_check_p)

    g_bare_intl = sb.if_start(var_ref("BareIsValidIntl"), COND_HAS_ANY_VALUE)
    sb.set_variable("CleanNumber", var_ref("DigitsOnly"))
    sb.if_else(g_bare_intl)
    sb.set_variable("LocalSubscriber", var_ref("DigitsOnly"))
    sb.set_text_var("NeedsAutoCountry", "yes")
    sb.if_end(g_bare_intl)

    sb.if_end(g_trunk)
    sb.if_end(g_is_expl)


def add_auto_country_code_stage(sb: ShortcutBuilder) -> None:
    sb.comment(
        "Stage 3: 100% Free Automatic Country Code Detector (runs only for local/bare numbers).\n"
        "• Tier 1: Native iOS CoreLocation (3km coarse accuracy -> Country -> embedded map)\n"
        "• Tier 2: Free keyless ipwho.is fallback (if Tier 1 empty & device is online)\n"
        "• Tier 3: Manual prompt only if both Location Services and Internet are off"
    )
    g_need = sb.if_start(var_ref("NeedsAutoCountry"), COND_EQUALS, compare_str="yes")
    sb.set_text_var("AutoCountryCode", "")

    # Tier 1: Native iOS CoreLocation (Three Kilometers)
    loc_ref = sb.get_current_location(accuracy="Three Kilometers", output_name="DeviceLocation")
    country_raw = sb.get_location_detail(loc_ref, prop="Country", output_name="DeviceCountryName")
    g_loc = sb.if_start(country_raw, COND_HAS_ANY_VALUE)
    country_lower = sb.change_case(country_raw, case_type="lowercase", output_name="DeviceCountryLower")
    loc_code = sb.get_dict_value(var_ref("CountryNameToCode"), [country_lower], output_name="LocationCallingCode")
    g_lcode = sb.if_start(loc_code, COND_HAS_ANY_VALUE)
    sb.set_variable("AutoCountryCode", loc_code)
    sb.set_text_var("ResolutionNote", ["Auto-added +", var_ref("AutoCountryCode"), " from iPhone Location"])
    sb.if_end(g_lcode)
    sb.if_end(g_loc)

    # Tier 2: Free Keyless IP-Geolocation Fallback
    g_t2 = sb.if_start(var_ref("AutoCountryCode"), COND_NO_VALUE)
    ext_ip = sb.get_external_ip(output_name="ExternalIPForGeo")
    g_online = sb.if_start(ext_ip, COND_HAS_ANY_VALUE)
    geo_raw = sb.download_url(
        url_parts=["https://ipwho.is/?fields=success,calling_code,country,country_code"],
        method="GET",
        headers=[("Accept", "application/json")],
        output_name="IPGeoResponse",
    )
    geo_dict = sb.detect_dictionary(geo_raw, output_name="IPGeoDict")
    geo_code_raw = sb.get_dict_value(geo_dict, "calling_code", output_name="IPGeoCallingCodeRaw")
    geo_code = sb.replace_text(geo_code_raw, NON_DIGITS_REGEX, "", regex=True, output_name="IPGeoCallingCode")
    g_gcode = sb.if_start(geo_code, COND_HAS_ANY_VALUE)
    sb.set_variable("AutoCountryCode", geo_code)
    sb.set_text_var("ResolutionNote", ["Auto-added +", var_ref("AutoCountryCode"), " from Network Location"])
    sb.if_end(g_gcode)
    sb.if_end(g_online)
    sb.if_end(g_t2)

    # Tier 3: Offline & No-Location Safety Net
    g_t3 = sb.if_start(var_ref("AutoCountryCode"), COND_NO_VALUE)
    manual_cc_raw = sb.ask_input(
        prompt="🌍 Location & Internet unavailable.\nEnter your country calling code (e.g. 971, 92, 91, 44, 1):",
        default_parts="",
        input_type="Text",
        output_name="FallbackCountryCodeRaw",
    )
    manual_cc = sb.replace_text(manual_cc_raw, NON_DIGITS_REGEX, "", regex=True, output_name="FallbackCountryCode")
    g_mempty = sb.if_start(manual_cc, COND_NO_VALUE)
    sb.stop_shortcut()
    sb.if_end(g_mempty)
    sb.set_variable("AutoCountryCode", manual_cc)
    sb.set_text_var("ResolutionNote", ["Added +", var_ref("AutoCountryCode"), " manually"])
    sb.if_end(g_t3)

    sb.set_text_var("CleanNumber", [var_ref("AutoCountryCode"), var_ref("LocalSubscriber")])
    sb.if_end(g_need)


def add_validate_and_format_stage(sb: ShortcutBuilder) -> None:
    sb.comment(
        "Stage 4: Offline ITU-T E.164 validation (7-15 digits + per-country digit length check), "
        "country/flag detection, and '+Code Subscriber' formatting."
    )
    valid_e164 = sb.match_text(var_ref("CleanNumber"), VALID_E164_REGEX, output_name="ValidE164Match")
    g_invalid = sb.if_start(valid_e164, COND_NO_VALUE)
    sb.alert(
        title="❌ Invalid Phone Number",
        message=[
            "The resulting number (+",
            var_ref("CleanNumber"),
            ") is not a valid 7–15 digit international phone number.\n\nPlease check the number and try again.",
        ],
        show_cancel=False,
    )
    sb.stop_shortcut()
    sb.if_end(g_invalid)

    # Longest-prefix lookup (4 -> 3 -> 2 -> 1)
    sb.set_text_var("CountryInfo", "")
    sb.set_text_var("DetectedCode", "")

    for plen in (4, 3, 2, 1):
        g_need_c = sb.if_start(var_ref("CountryInfo"), COND_NO_VALUE)
        pm = sb.match_text(var_ref("CleanNumber"), f"^[0-9]{{{plen}}}", output_name=f"FinalPrefix{plen}")
        c_val = sb.get_dict_value(var_ref("CountryPrefixMap"), [pm], output_name=f"FinalCountry{plen}")
        g_hit = sb.if_start(c_val, COND_HAS_ANY_VALUE)
        sb.set_variable("CountryInfo", c_val)
        sb.set_variable("DetectedCode", pm)
        sb.if_end(g_hit)
        sb.if_end(g_need_c)

    # Per-country E.164 length verification (100% free offline typo detector!)
    final_len = sb.count_characters(var_ref("CleanNumber"), output_name="FinalDigitCount")
    sb.set_variable("FinalDigitCount", final_len)

    g_unk = sb.if_start(var_ref("CountryInfo"), COND_NO_VALUE)
    sb.set_text_var("CountryInfo", "🌍 Unknown Country / Region")
    sb.set_text_var("SubscriberPart", var_ref("CleanNumber"))
    sb.set_text_var("FormattedDisplay", ["+", var_ref("CleanNumber")])
    sb.set_text_var("StatusBanner", "⚠️ Unknown Country Code — Double-Check Number")
    sb.if_else(g_unk)
    sub_part = sb.replace_text(
        var_ref("CleanNumber"),
        ["^", var_ref("DetectedCode")],
        "",
        regex=True,
        output_name="SubscriberPart",
    )
    sb.set_variable("SubscriberPart", sub_part)
    sb.set_text_var("FormattedDisplay", ["+", var_ref("DetectedCode"), " ", var_ref("SubscriberPart")])

    exact_len_ok = sb.get_dict_value(
        var_ref("ValidPrefixLengths"),
        [var_ref("DetectedCode"), "_", var_ref("FinalDigitCount")],
        output_name="CountryLengthValid",
    )
    g_len_ok = sb.if_start(exact_len_ok, COND_HAS_ANY_VALUE)
    sb.set_text_var("StatusBanner", "✅ Valid Number • Ready for WhatsApp")
    sb.if_else(g_len_ok)
    sb.set_text_var("StatusBanner", "⚠️ Unusual Digit Length for This Country (Double-Check)")
    sb.if_end(g_len_ok)
    sb.if_end(g_unk)


def _add_change_country_code_flow(sb: ShortcutBuilder) -> None:
    new_cc_raw = sb.ask_input(
        prompt=["Enter new country code for ", var_ref("SubscriberPart"), " (without +):"],
        default_parts="",
        input_type="Text",
        output_name="OverrideCCRaw",
    )
    new_cc = sb.replace_text(new_cc_raw, NON_DIGITS_REGEX, "", regex=True, output_name="OverrideCC")
    g_empty = sb.if_start(new_cc, COND_NO_VALUE)
    sb.stop_shortcut()
    sb.if_end(g_empty)

    sb.set_text_var("CleanNumber", [new_cc, var_ref("SubscriberPart")])
    sb.set_text_var("FormattedDisplay", ["+", new_cc, " ", var_ref("SubscriberPart")])
    sb.set_text_var("ResolutionNote", ["Changed to +", new_cc])

    new_cinfo = sb.get_dict_value(var_ref("CountryPrefixMap"), [new_cc], output_name="OverrideCountryInfo")
    g_cinfo = sb.if_start(new_cinfo, COND_HAS_ANY_VALUE)
    sb.set_variable("CountryInfo", new_cinfo)
    sb.if_else(g_cinfo)
    sb.set_text_var("CountryInfo", ["🌍 Country Code (+", new_cc, ")"])
    sb.if_end(g_cinfo)

    m_next = sb.menu_start(
        prompt=["Updated to ", var_ref("FormattedDisplay"), "\n", var_ref("CountryInfo")],
        items=["💬 Chat", "📞 Call (WhatsApp)", "❌ Cancel"],
    )
    sb.menu_case(m_next, "💬 Chat")
    sb.set_text_var("ChosenAction", "chat")
    sb.menu_case(m_next, "📞 Call (WhatsApp)")
    sb.set_text_var("ChosenAction", "call")
    sb.menu_case(m_next, "❌ Cancel")
    sb.stop_shortcut()
    sb.menu_end(m_next)


def add_action_menu_stage(sb: ShortcutBuilder, version: str) -> None:
    sb.comment("Stage 5: Interactive prompt showing status badge, country, formatted number, and actions.")
    sb.set_text_var("ChosenAction", "")
    sb.set_text_var("EncodedMessage", "")

    m_main = sb.menu_start(
        prompt=[
            var_ref("StatusBanner"),
            "\n",
            var_ref("FormattedDisplay"),
            "\n",
            var_ref("CountryInfo"),
            "\n(",
            var_ref("ResolutionNote"),
            ")",
        ],
        items=[
            "💬 Chat",
            "📞 Call (WhatsApp)",
            "✍️ Chat with Quick Message",
            "📱 Regular Phone Call",
            "✉️ Send SMS / iMessage",
            "🌍 Change Country Code",
            "👤 Save to Contacts",
            "🔗 Copy wa.me Link",
            "🔄 Check for Update",
            "❌ Cancel",
        ],
    )
    sb.menu_case(m_main, "💬 Chat")
    sb.set_text_var("ChosenAction", "chat")

    sb.menu_case(m_main, "📞 Call (WhatsApp)")
    sb.set_text_var("ChosenAction", "call")

    sb.menu_case(m_main, "✍️ Chat with Quick Message")
    m_msg = sb.menu_start(
        prompt=["Quick Message for ", var_ref("FormattedDisplay"), ":"],
        items=[
            "👋 Hello!",
            "💼 Hello, reaching out regarding your inquiry.",
            "📍 Could you please share your location?",
            "✏️ Type Custom Message...",
            "❌ Cancel",
        ],
    )
    sb.menu_case(m_msg, "👋 Hello!")
    sb.set_text_var("RawMessage", "Hello!")

    sb.menu_case(m_msg, "💼 Hello, reaching out regarding your inquiry.")
    sb.set_text_var("RawMessage", "Hello, reaching out regarding your inquiry.")

    sb.menu_case(m_msg, "📍 Could you please share your location?")
    sb.set_text_var("RawMessage", "Could you please share your location?")

    sb.menu_case(m_msg, "✏️ Type Custom Message...")
    custom_msg = sb.ask_input(
        prompt="Enter your WhatsApp message:",
        default_parts="",
        input_type="Text",
        output_name="CustomMessage",
    )
    sb.set_variable("RawMessage", custom_msg)

    sb.menu_case(m_msg, "❌ Cancel")
    sb.stop_shortcut()
    sb.menu_end(m_msg)

    enc_msg = sb.url_encode(var_ref("RawMessage"), output_name="EncodedMsg")
    sb.set_variable("EncodedMessage", enc_msg)
    sb.set_text_var("ChosenAction", "chat")

    sb.menu_case(m_main, "📱 Regular Phone Call")
    sb.open_url(["tel:+", var_ref("CleanNumber")])
    sb.stop_shortcut()

    sb.menu_case(m_main, "✉️ Send SMS / iMessage")
    sb.open_url(["sms:+", var_ref("CleanNumber")])
    sb.stop_shortcut()

    sb.menu_case(m_main, "🌍 Change Country Code")
    _add_change_country_code_flow(sb)

    sb.menu_case(m_main, "👤 Save to Contacts")
    sb.save_contact_vcard()
    sb.stop_shortcut()

    sb.menu_case(m_main, "🔗 Copy wa.me Link")
    wame_link = sb.text(["https://wa.me/", var_ref("CleanNumber")], output_name="WaMeLink")
    sb.set_clipboard(wame_link)
    sb.notification(
        title="🔗 WhatsApp Link Copied",
        body=["https://wa.me/", var_ref("CleanNumber"), " (", var_ref("CountryInfo"), ")"],
        sound=False,
    )
    sb.stop_shortcut()

    sb.menu_case(m_main, "🔄 Check for Update")
    manual_ip = sb.get_external_ip(output_name="ExternalIPForManualUpdate")
    g_monline = sb.if_start(manual_ip, COND_HAS_ANY_VALUE)
    _add_remote_update_check_body(sb, version=version, interactive=True)
    sb.if_else(g_monline)
    sb.alert(
        title="📴 Offline",
        message=f"Connect to the internet to check for updates.\nInstalled version: v{version}",
        show_cancel=False,
    )
    sb.stop_shortcut()
    sb.if_end(g_monline)

    sb.menu_case(m_main, "❌ Cancel")
    sb.stop_shortcut()
    sb.menu_end(m_main)


def add_account_launcher_stage(sb: ShortcutBuilder) -> None:
    sb.comment(
        "Stage 6: Explicit WhatsApp Business (whatsapp-smb://) vs. Normal WhatsApp (whatsapp-consumer://) chooser & launch."
    )
    g_launch = sb.if_start(var_ref("ChosenAction"), COND_HAS_ANY_VALUE)

    m_acct = sb.menu_start(
        prompt=[
            "Choose WhatsApp Account\n",
            var_ref("FormattedDisplay"),
            "\n",
            var_ref("CountryInfo"),
        ],
        items=[
            "💼 WhatsApp Business",
            "💚 Normal WhatsApp",
            "🌐 Universal Link (wa.me)",
            "❌ Cancel",
        ],
    )
    sb.menu_case(m_acct, "💼 WhatsApp Business")
    sb.set_text_var("AppScheme", "whatsapp-smb")

    sb.menu_case(m_acct, "💚 Normal WhatsApp")
    sb.set_text_var("AppScheme", "whatsapp-consumer")

    sb.menu_case(m_acct, "🌐 Universal Link (wa.me)")
    sb.set_text_var("AppScheme", "wame")

    sb.menu_case(m_acct, "❌ Cancel")
    sb.stop_shortcut()
    sb.menu_end(m_acct)

    g_is_call = sb.if_start(var_ref("ChosenAction"), COND_EQUALS, compare_str="call")
    sb.notification(
        title=["📞 Ready to Call ", var_ref("FormattedDisplay")],
        body="Chat opened — tap the Phone or Video icon at top right to start your WhatsApp call.",
        sound=False,
    )
    sb.if_end(g_is_call)

    g_wame = sb.if_start(var_ref("AppScheme"), COND_EQUALS, compare_str="wame")
    g_wm = sb.if_start(var_ref("EncodedMessage"), COND_HAS_ANY_VALUE)
    sb.open_url(["https://wa.me/", var_ref("CleanNumber"), "?text=", var_ref("EncodedMessage")])
    sb.if_else(g_wm)
    sb.open_url(["https://wa.me/", var_ref("CleanNumber")])
    sb.if_end(g_wm)

    sb.if_else(g_wame)
    g_am = sb.if_start(var_ref("EncodedMessage"), COND_HAS_ANY_VALUE)
    sb.open_url([
        var_ref("AppScheme"),
        "://send?phone=",
        var_ref("CleanNumber"),
        "&text=",
        var_ref("EncodedMessage"),
    ])
    sb.if_else(g_am)
    sb.open_url([var_ref("AppScheme"), "://send?phone=", var_ref("CleanNumber")])
    sb.if_end(g_am)
    sb.if_end(g_wame)

    sb.if_end(g_launch)


def build_whatsapp_shortcut(version: str = DEFAULT_VERSION) -> dict[str, Any]:
    sb = ShortcutBuilder()
    add_header_comment(sb, version=version)
    add_auto_daily_update_stage(sb, version=version)
    add_smart_input_stage(sb)
    add_embedded_maps_stage(sb)
    add_numeral_and_classify_stage(sb)
    add_auto_country_code_stage(sb)
    add_validate_and_format_stage(sb)
    add_action_menu_stage(sb, version=version)
    add_account_launcher_stage(sb)

    return {
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowClientVersion": "2605.0.5",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 431817727,  # Green
            "WFWorkflowIconGlyphNumber": 59771,     # Chat bubble glyph
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowTypes": [
            "NCWidget",
            "WatchKit",
            "ActionExtension",
        ],
        "WFWorkflowInputContentItemClasses": [
            "WFPhoneNumberContentItem",
            "WFStringContentItem",
            "WFContactContentItem",
            "WFURLContentItem",
        ],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowNoInputBehavior": {
            "Name": "WFWorkflowNoInputBehaviorContinue",
            "Parameters": {},
        },
        "WFWorkflowActions": sb.actions,
    }


# ---------------------------------------------------------------------------
# Reference Simulator & Strict Structural Validator (--test)
# ---------------------------------------------------------------------------
def simulate_pipeline(
    raw_input: str,
    device_country_name: str | None = "United Arab Emirates",
    ip_geo_calling_code: str | None = None,
) -> tuple[str, str, str, bool] | None:
    """
    Simulates Stages 2–4:
    returns (clean_number, formatted_display, country_label, exact_country_length_valid) or None.
    """
    prefix_map, valid_lengths, name_to_code = build_country_maps()

    trimmed = re.sub(TRIM_WHITESPACE_REGEX, "", raw_input)
    if not trimmed:
        return None

    norm = trimmed
    for pattern, digit in ARABIC_PERSIAN_DIGIT_MAP:
        norm = re.sub(pattern, digit, norm)

    has_explicit_intl = bool(re.search(EXPLICIT_INTL_REGEX, norm))
    digits = re.sub(NON_DIGITS_REGEX, "", norm)
    if not digits:
        return None

    needs_auto = False
    local_sub = ""
    clean = ""

    if has_explicit_intl:
        clean = re.sub(DOUBLE_ZERO_REGEX, "", digits)
    elif re.search(SINGLE_ZERO_MATCH_REGEX, digits):
        local_sub = re.sub(LEADING_ZEROS_REGEX, "", digits)
        needs_auto = True
    else:
        bare_len = len(digits)
        bare_valid = any(f"{digits[:plen]}_{bare_len}" in valid_lengths for plen in (4, 3, 2, 1))
        if bare_valid:
            clean = digits
        else:
            local_sub = digits
            needs_auto = True

    if needs_auto:
        auto_cc = ""
        if device_country_name:
            auto_cc = name_to_code.get(device_country_name.lower(), "")
        if not auto_cc and ip_geo_calling_code:
            auto_cc = re.sub(NON_DIGITS_REGEX, "", ip_geo_calling_code)
        if not auto_cc:
            return None
        clean = auto_cc + local_sub

    if not re.search(VALID_E164_REGEX, clean):
        return None

    country_info = "🌍 Unknown Country / Region"
    detected_code = ""
    for plen in (4, 3, 2, 1):
        p = clean[:plen]
        if p in prefix_map:
            country_info = prefix_map[p]
            detected_code = p
            break

    formatted = f"+{detected_code} {clean[len(detected_code):]}" if detected_code else f"+{clean}"
    exact_len_ok = bool(detected_code and f"{detected_code}_{len(clean)}" in valid_lengths)
    return clean, formatted, country_info, exact_len_ok


def validate_shortcut_structure(shortcut: dict[str, Any]) -> None:
    actions = shortcut["WFWorkflowActions"]
    assert len(actions) > 50, f"Unexpectedly few actions: {len(actions)}"

    # Ensure zero API-key / paid-provider remnants exist anywhere in the shortcut
    raw_text = json.dumps(shortcut, ensure_ascii=False).lower()
    for forbidden in ("whapi", "green-api", "greenapi", "api_key", "authorization", "default_country_code"):
        assert forbidden not in raw_text, f"Forbidden API/config string {forbidden!r} found in free shortcut!"

    stack: list[tuple[str, str]] = []
    seen_uuids: set[str] = set()

    def verify_recursive(obj: Any, path: str) -> None:
        if isinstance(obj, dict):
            assert "WFNumberValue" not in obj, f"Forbidden fragile WFNumberValue found at {path}"

            if obj.get("WFSerializationType") == "WFTextTokenString":
                val = obj["Value"]
                s = val["string"]
                s_utf16 = s.encode("utf-16-le")
                for rng, att in val.get("attachmentsByRange", {}).items():
                    m = re.fullmatch(r"\{(\d+), (\d+)\}", rng)
                    assert m, f"Invalid range {rng} at {path}"
                    idx, length = int(m.group(1)), int(m.group(2))
                    assert length == 1, f"Expected length 1 at {path}"
                    char = s_utf16[idx * 2 : (idx + 1) * 2].decode("utf-16-le")
                    assert char == "\ufffc", f"Range {rng} points to {char!r} instead of \\ufffc at {path}"
                    if att.get("Type") == "ActionOutput":
                        assert att["OutputUUID"] in seen_uuids, (
                            f"OutputUUID {att['OutputUUID']} referenced before definition at {path}"
                        )
            elif obj.get("WFSerializationType") == "WFTextTokenAttachment":
                att = obj["Value"]
                if att.get("Type") == "ActionOutput":
                    assert att["OutputUUID"] in seen_uuids, (
                        f"OutputUUID {att['OutputUUID']} referenced before definition at {path}"
                    )
            for k, v in obj.items():
                verify_recursive(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                verify_recursive(v, f"{path}[{i}]")

    for i, action in enumerate(actions):
        ident = action["WFWorkflowActionIdentifier"]
        params = action["WFWorkflowActionParameters"]
        verify_recursive(params, f"actions[{i}]({ident})")

        if "UUID" in params:
            seen_uuids.add(params["UUID"])

        if ident in ("is.workflow.actions.conditional", "is.workflow.actions.choosefrommenu"):
            gid = params["GroupingIdentifier"]
            mode = params["WFControlFlowMode"]
            if mode == 0:
                stack.append((gid, ident))
            elif mode == 1:
                assert stack and stack[-1] == (gid, ident), f"Mismatched branch at action {i}"
            elif mode == 2:
                assert stack and stack[-1] == (gid, ident), f"Mismatched close at action {i}"
                stack.pop()
            else:
                raise AssertionError(f"Unknown WFControlFlowMode: {mode}")

    assert not stack, f"Unclosed control-flow blocks: {stack}"


def build_version_manifest(version: str, notes: str) -> dict[str, str]:
    assert re.fullmatch(SEMVER_REGEX, version), f"Invalid SemVer version: {version!r}"
    return {
        "version": version,
        "release_date": date.today().isoformat(),
        "notes": notes,
        "download_url": LATEST_SHORTCUT_URL,
    }


def run_tests(version: str = DEFAULT_VERSION, notes: str = DEFAULT_RELEASE_NOTES) -> None:
    print("Running 100% Free Edition + Self-Updater unit tests & structural validation...")

    cases: list[tuple[str, str | None, str | None, str, str, bool]] = [
        # (raw_input, device_country, ip_geo_code, expected_clean, expected_country_substr, expected_exact_len_ok)
        ("501234567", "United Arab Emirates", None, "971501234567", "United Arab Emirates", True),
        ("050 123 4567", "United Arab Emirates", None, "971501234567", "United Arab Emirates", True),
        ("9876543210", "India", None, "919876543210", "India", True),
        ("3001234567", "Pakistan", None, "923001234567", "Pakistan", True),
        ("0300-1234567", "Pakistan", None, "923001234567", "Pakistan", True),
        ("4155551234", "United States", None, "14155551234", "United States", True),
        ("(415) 555-1234", "United States of America", None, "14155551234", "United States", True),
        ("07700 900077", "United Kingdom", None, "447700900077", "United Kingdom", True),
        ("551234567", "Saudi Arabia", None, "966551234567", "Saudi Arabia", True),

        # Explicit international
        ("+44 7700 900077", "United Arab Emirates", None, "447700900077", "United Kingdom", True),
        ("0092 300 1234567", "United Arab Emirates", None, "923001234567", "Pakistan", True),
        ("\u200e+971\u202a 50-123-4567\u202c", "United States", None, "971501234567", "United Arab Emirates", True),
        ("+1-876-555-0199", "United Arab Emirates", None, "18765550199", "Jamaica", True),
        ("+1-242-555-0199", "United Arab Emirates", None, "12425550199", "Bahamas", True),
        ("+7 701 123 4567", "United Arab Emirates", None, "77011234567", "Kazakhstan", True),
        ("+7 916 123 4567", "United Arab Emirates", None, "79161234567", "Russia", True),

        # Bare international (no double-prepending)
        ("971501234567", "United Arab Emirates", None, "971501234567", "United Arab Emirates", True),
        ("447700900077", "United Arab Emirates", None, "447700900077", "United Kingdom", True),
        ("923001234567", "United Arab Emirates", None, "923001234567", "Pakistan", True),
        ("14155552671", "United Arab Emirates", None, "14155552671", "United States", True),

        # Arabic-Indic & Persian numerals
        ("٠٥٠ ١٢٣ ٤٥٦٧", "United Arab Emirates", None, "971501234567", "United Arab Emirates", True),
        ("+٩٧١ ٥٠ ١٢٣ ٤٥٦٧", "United States", None, "971501234567", "United Arab Emirates", True),
        ("۰۹۱۲۳۴۵۶۷۸۹", "Iran", None, "989123456789", "Iran", True),

        # Tier-2 free keyless IP-geo fallback
        ("0501234567", "الإمارات العربية المتحدة", "971", "971501234567", "United Arab Emirates", True),
        ("03001234567", None, "+92", "923001234567", "Pakistan", True),
        ("05551234567", "Türkiye", None, "905551234567", "Turkey", True),

        # Offline typo detection: missing digit in UAE number (+971 50123456 = 11 digits instead of 12)
        ("+971 50123456", "United Arab Emirates", None, "97150123456", "United Arab Emirates", False),
    ]

    for raw, loc, geo, exp_clean, exp_country, exp_len_ok in cases:
        res = simulate_pipeline(raw, device_country_name=loc, ip_geo_calling_code=geo)
        assert res is not None, f"Unexpected None for {raw!r}"
        clean, formatted, country, len_ok = res
        assert clean == exp_clean, f"{raw!r} -> clean={clean!r}, expected {exp_clean!r}"
        assert exp_country in country, f"{raw!r} -> country={country!r}, expected {exp_country!r}"
        assert len_ok is exp_len_ok, f"{raw!r} -> len_ok={len_ok}, expected {exp_len_ok}"
        assert formatted.startswith("+")

    for bad in ("", "   ", "hello world", "+123", "+1234567890123456"):
        assert simulate_pipeline(bad) is None, f"Expected None for invalid input {bad!r}"

    assert re.search(CLIPBOARD_PHONE_REGEX, "+971 50 123 4567")
    assert re.search(CLIPBOARD_PHONE_REGEX, "\u200e+1 (415) 555-2671\u202c")
    assert re.search(CLIPBOARD_PHONE_REGEX, "٠٥٠ ١٢٣ ٤٥٦٧")
    assert re.search(CLIPBOARD_PHONE_REGEX, "۰۹۱۲۳۴۵۶۷۸۹")
    assert not re.search(CLIPBOARD_PHONE_REGEX, "         ")
    assert not re.search(CLIPBOARD_PHONE_REGEX, "Check https://example.com/12345678")

    # Self-updater SemVer & trusted-URL security guard tests
    manifest = build_version_manifest(version, notes)
    assert re.fullmatch(SEMVER_REGEX, manifest["version"])
    assert re.fullmatch(TRUSTED_DOWNLOAD_URL_REGEX, manifest["download_url"])
    assert not re.fullmatch(SEMVER_REGEX, "<html>Hotel Wi-Fi Login</html>")
    assert not re.fullmatch(SEMVER_REGEX, "")
    assert not re.fullmatch(
        TRUSTED_DOWNLOAD_URL_REGEX,
        "https://evil.example.com/WhatsApp_Smart_Lookup.shortcut",
    )

    shortcut = build_whatsapp_shortcut(version=version)
    validate_shortcut_structure(shortcut)
    raw_bytes = plistlib.dumps(shortcut, fmt=plistlib.FMT_BINARY)
    reparsed = plistlib.loads(raw_bytes)
    assert len(reparsed["WFWorkflowActions"]) == len(shortcut["WFWorkflowActions"])

    p_map, v_len, n_map = build_country_maps()
    print(
        f"ALL FREE-EDITION v{version} TESTS PASSED! "
        f"({len(p_map)} prefixes, {len(v_len)} E.164 prefix-length rules, "
        f"{len(n_map)} country-name aliases, "
        f"{len(shortcut['WFWorkflowActions'])} actions, "
        f"{len(raw_bytes):,} bytes binary plist — ZERO API keys!)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 100% Free WhatsApp Smart Lookup Apple Shortcut.")
    parser.add_argument("--test", action="store_true", help="Run full unit tests & plist validation.")
    parser.add_argument("--version", default=DEFAULT_VERSION, help=f"SemVer version (default: {DEFAULT_VERSION}).")
    parser.add_argument("--notes", default=DEFAULT_RELEASE_NOTES, help="Release notes for version.json.")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("version.json"),
        help="Path to write synced version.json manifest.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("WhatsApp_Smart_Lookup_unsigned.shortcut"),
        help="Output path for unsigned binary .shortcut file.",
    )
    args = parser.parse_args()

    if args.test:
        run_tests(version=args.version, notes=args.notes)

    manifest = build_version_manifest(args.version, args.notes)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    shortcut = build_whatsapp_shortcut(version=args.version)
    validate_shortcut_structure(shortcut)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as f:
        plistlib.dump(shortcut, f, fmt=plistlib.FMT_BINARY)

    print(
        f"Generated unsigned free shortcut v{args.version}: {args.output.resolve()} "
        f"({args.output.stat().st_size:,} bytes) + synced {args.manifest.name}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
