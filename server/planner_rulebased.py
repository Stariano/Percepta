import re
from typing import List
from .schemas import Node, PlanStep, PlanResponse

def _find(nodes: List[Node], predicate):
    for n in nodes:
        if predicate(n):
            return n
    return None

def plan(instruction: str, url: str, nodes: List[Node]) -> PlanResponse:
    ins = instruction.strip()
    steps: List[PlanStep] = []
    rationale = []

    in_todomvc = "todomvc.com/examples/react/dist/" in url

    # 1) Add a todo: <text>
    m = re.match(r"(?i)\s*add a todo:\s*(.+)", ins)
    if m:
        text = m.group(1).strip()

        # Guard: if the todo already exists as a label, do nothing
        already = _find(nodes, lambda n: n.tag == 'label' and text.lower() in n.text.lower())
        if already:
            return PlanResponse(plan=[], rationale="Todo already present; nothing to do.")

        if in_todomvc:
            sel = "input.new-todo"
            steps += [
                PlanStep(type="SCROLL", selector=sel),
                PlanStep(type="TYPE",   selector=sel, text=text),
            ]
            return PlanResponse(plan=steps, rationale="TodoMVC: type then Enter in input.new-todo")

        # generic fallback
        target = _find(
            nodes,
            lambda n: n.tag == 'input' and (
                'new-todo' in n.className.lower() or
                'what needs to be done' in n.placeholder.lower()
            )
        )
        if target:
            sel = short_sel(target)
            steps += [
                PlanStep(type="SCROLL", selector=sel),
                PlanStep(type="TYPE",   selector=sel, text=text),
            ]
            return PlanResponse(plan=steps, rationale="Generic: match todo input by class/placeholder")

    # 2) Mark <text> as completed
    m = re.match(r"(?i)\s*mark\s+(.+?)\s+as\s+completed", ins)
    if m:
        todo = m.group(1).strip().lower()
        if in_todomvc:
            label = _find(nodes, lambda n: n.tag == 'label' and todo in n.text.lower())
            if label:
                parent = " > ".join(label.selector.split(" > ")[:-1])
                checkbox_sel = parent + " > input.toggle:nth-of-type(1)"
                steps += [
                    PlanStep(type="SCROLL", selector=checkbox_sel),
                    PlanStep(type="CLICK",  selector=checkbox_sel),
                ]
                return PlanResponse(plan=steps, rationale=f"Toggle checkbox for '{todo}'")

    # 3) Delete <text>
    m = re.match(r"(?i)\s*delete\s+(.+)", ins)
    if m:
        todo = m.group(1).strip().lower()
        if in_todomvc:
            li = _find(nodes, lambda n: n.tag == 'li' and todo in n.text.lower())
            if li:
                destroy_sel = li.selector + " > div.view:nth-of-type(1) > button.destroy:nth-of-type(1)"
                li_sel = short_sel(li)
                steps += [
                    PlanStep(type="SCROLL", selector=li_sel),
                    PlanStep(type="HOVER",  selector=li_sel),
                    PlanStep(type="CLICK",  selector=destroy_sel),
                ]
                return PlanResponse(plan=steps, rationale=f"Click destroy for '{todo}'")

    # 4) Filter by All|Active|Completed
    m = re.match(r"(?i)\s*filter\s+by\s+(all|active|completed)", ins)
    if m:
        tgt = m.group(1).lower()
        if in_todomvc:
            mapping = {"all": "#/", "active": "#/active", "completed": "#/completed"}
            sel = f'footer .filters a[href="{mapping[tgt]}"]'
            steps += [
                PlanStep(type="SCROLL", selector=sel),
                PlanStep(type="CLICK",  selector=sel),
            ]
            return PlanResponse(plan=steps, rationale=f"Click '{tgt}' filter")

    # 5) Clear completed
    if re.match(r"(?i)\s*clear\s+completed", ins):
        if in_todomvc:
            sel = "button.clear-completed"
            steps += [
                PlanStep(type="SCROLL", selector=sel),
                PlanStep(type="CLICK",  selector=sel),
            ]
            return PlanResponse(plan=steps, rationale="Click Clear completed")

    # Fallback: try to click any button/link containing first keyword
    keyword = ins.lower().split()[0] if ins else ""
    node = _find(nodes, lambda n: n.tag in {'button', 'a'} and keyword and keyword in n.text.lower())
    if node:
        sel = short_sel(node)
        steps += [
            PlanStep(type="SCROLL", selector=sel),
            PlanStep(type="CLICK",  selector=sel),
        ]
        return PlanResponse(plan=steps, rationale=f"Fallback click on '{node.text}'")

    return PlanResponse(plan=[], rationale="No rule matched; refine instruction.")

def short_sel(n: Node):
    # prefer id
    if '#' in n.selector.split(' > ')[0]: 
        return n.selector.split(' > ')[0]
    # common patterns
    if n.tag == 'input' and 'new-todo' in n.className:
        return 'input.new-todo'
    return n.selector
