"""Clarifier agent: lists missing or vague information as questions for the officer."""
import re


def run(problem: dict) -> list[str]:
    text = problem["posted_text"].lower()
    types = {c["type"] for c in problem["cards"]}
    questions = []
    if not problem.get("budget_inr_3yr"):
        questions.append("No budget is given. What is the maximum, and over how many years?")
    elif not re.search(r"3 years|running cost", text):
        questions.append("Is the budget only for buying, or does it include 3 years of running costs?")
    if not problem.get("scale"):
        questions.append("No scale is given. How many sites, devices or users must be covered?")
    if "patent" not in types:
        questions.append("The patent rule is not set. Is a patent required, preferred or not needed?")
    if not re.search(r"month|week|deadline|within \d", text):
        questions.append("No timeline is given. By when must the system be live?")
    if re.search(r"farmer|parent|child|student", text) and not re.search(r"smartphone|phone|sms", text):
        questions.append("Do the users have smartphones, or must alerts work on basic phones?")
    return questions
