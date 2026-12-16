import main


def fake_llm(text):
    quantity, _, dish = text.partition(" ")
    if not quantity.isdigit():
        return {"dish_name": None, "required_quantity": 0}
    return {"dish_name": dish, "required_quantity": int(quantity)}


def outcomes(values):
    it = iter(values)
    return lambda: 0.0 if next(it) else 0.99  # True = success


def setup(cook=(), serve=()):
    main.llm_extract_order = fake_llm
    main.MENU.update({"Burger": 5, "Pizza": 5, "Masala Dosa": 5})
    main.COOK_RANDOM, main.SERVE_RANDOM = outcomes(cook), outcomes(serve)
    return str(uuid.uuid4())


def tc1():
    t = setup()
    assert main.start_order("what is the weather", t)["status"] == "unrelated"
    t = str(uuid.uuid4())
    assert main.start_order("8 Burger", t)["waiting"]
    assert main.resume_order(t, "new", "1 Sushi")["waiting"]
    assert main.resume_order(t, "new", "1 Tacos")["waiting"]
    r = main.resume_order(t, "new", "1 Ramen")
    assert r["order_retry_attempts"] == 0 and r["final_result"] == "not_completed", r


def tc2():
    t = setup([False, True, True], [False, True])
    r = main.start_order("2 Pizza", t)
    assert r["final_result"] == "completed", r
    assert (r["cook_retry_attempts"], r["serve_retry_attempts"]) == (0, 1), r


def tc3():
    t = setup([False, True, True], [False, False])
    assert main.start_order("8 Burger", t)["waiting"]
    r = main.resume_order(t, "new", "1 Masala Dosa")
    assert r["final_result"] == "not_completed" and r["cook_retry_attempts"] == 0, r
    assert main.MENU["Masala Dosa"] == 5, "stock should be returned"


if __name__ == "__main__":
    for tc in (tc1, tc2, tc3):
        try:
            tc()
            print(tc.__name__.upper(), "PASS")
        except AssertionError as error:
            print(tc.__name__.upper(), "FAIL", error)
