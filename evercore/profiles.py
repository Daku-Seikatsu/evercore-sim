"""Deterministic offline scenario profiles. Labels are original and mechanics explicit."""
import re
from .challenges import Challenge

def select(prompt):
    p=prompt.lower()
    if re.search(r"\b(?:dystopi\w*|surveillance|forced labor|authoritarian|resistance movement\w*|oppression|black markets?)\b",p):
        return "dystopian",(
            Challenge("labor_dispute","Resolve a labor quota dispute",interval=9,approach="social",difficulty=75,impact_stat="energy",impact=20,benefit_stat="energy",benefit=25),
            Challenge("surveillance","Respond to a surveillance inspection",interval=13,approach="skill",difficulty=100,impact_stat="reputation",impact=8,benefit_stat="reputation",benefit=12),
            Challenge("underground_aid","Coordinate discreet community aid",interval=17,approach="social",difficulty=85,impact_stat="health",impact=12,benefit_stat="health",benefit=20),
            Challenge("market_dispute","Negotiate a restricted market dispute",interval=11,approach="social",difficulty=85,impact_stat="energy",impact=10,benefit_stat="reputation",benefit=10),
            Challenge("industrial_incident","Repair a manufacturing breakdown",interval=8,approach="skill",difficulty=90,impact_stat="energy",impact=15,benefit_stat="skill",benefit=5,sector="manufacturing"),
            Challenge("civic_resistance","Mediate a civic protest",interval=23,approach="social",difficulty=110,impact_stat="reputation",impact=5,benefit_stat="reputation",benefit=15),
        )
    if re.search(r"\b(?:zombies?|outbreak|pandemic|infection|plague)\b",p):
        return "outbreak",(
            Challenge("medical_aid","Respond to a medical emergency",interval=7,impact_stat="health",impact=20,benefit_stat="health",benefit=25),
            Challenge("quarantine","Manage a quarantine dispute",interval=13,approach="social",difficulty=90,impact_stat="energy",benefit_stat="reputation"),
            Challenge("rescue","Assist an isolated survivor",interval=11,approach="courage",impact_stat="health",impact=15,benefit_stat="health",benefit=20),
        )
    if re.search(r"\b(?:space|spaceships?|galaxy|colonies|colony|planets?|orbital|interstellar|spacecraft)\b",p):
        return "space",(
            Challenge("life_support","Repair a life-support fault",interval=9,impact_stat="health",impact=15,benefit_stat="health",benefit=20),
            Challenge("signal","Investigate an unexpected signal",interval=16,benefit_stat="skill",benefit=5),
            Challenge("maintenance","Resolve a station maintenance incident",interval=12,impact_stat="energy",impact=20,benefit_stat="energy",benefit=25),
        )
    if re.search(r"\b(?:school|campus|university|students?|academy)\b",p):
        return "campus",(
            Challenge("study","Coordinate a study session",interval=7,benefit_stat="skill",benefit=6),
            Challenge("competition","Prepare for a campus competition",interval=14,approach="skill",benefit_stat="reputation"),
            Challenge("community","Resolve a community disagreement",interval=11,approach="social",benefit_stat="reputation"),
        )
    if re.search(r"\b(?:tournament|contest|competition|sports|arena)\b",p):
        return "competition",(
            Challenge("training","Complete a training challenge",interval=5,approach="skill",benefit_stat="skill",benefit=6),
            Challenge("trial","Participate in a competitive trial",interval=12,approach="courage",difficulty=115,benefit_stat="reputation"),
            Challenge("teamwork","Resolve a team coordination dispute",interval=9,approach="social",benefit_stat="energy"),
        )
    if re.search(r"\b(?:cyberpunk|metropolis|modern city|crime syndicate|urban)\b",p):
        return "urban",(
            Challenge("infrastructure","Repair an infrastructure fault",interval=9,benefit_stat="energy"),
            Challenge("neighborhood","Mediate a neighborhood dispute",interval=13,approach="social",benefit_stat="reputation"),
            Challenge("investigation","Investigate a suspicious incident",interval=17,approach="skill",benefit_stat="skill"),
        )
    return "classic",()
