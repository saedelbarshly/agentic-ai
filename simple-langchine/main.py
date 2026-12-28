# Your code goes here
from langchain.chat_models import init_chat_model
from langchain_core.prompts import PromptTemplate

prompt_template_str = """
Your task is to explain the concept of {concept} to me in a way that is:

1. Clear and intuitive
2. Concise (in under 100 words)
3. Tailored specifically to me and what I already know

Use the following information about me to personalize your explanation:

- Background: Software engineering and AI
- Professional interests: Agentic applications, tools, context, and enterprise AI

Keep the personalization subtle and natural. Avoid references that don't
 genuinely enhance my understanding of the concept.
"""


prompt_template = PromptTemplate.from_template(prompt_template_str)
concept = "Onnx"
prompt = prompt_template.format(concept=concept)

# print(prompt

model = init_chat_model("gpt-6-luna", model_provider="openai")
response = model.invoke(prompt)
print(response.text)



# Your code goes here
from langchain.chat_models import init_chat_model
from langchain_core.prompts import PromptTemplate
import gradio as gr
prompt_template_str = """
Your task is to explain the concept of {concept} to me in a way that is:

1. Clear and intuitive
2. Concise (in under 100 words)
3. Tailored specifically to me and what I already know

Use the following information about me to personalize your explanation:

- Background: Software engineering and AI
- Professional interests: Agentic applications, tools, context, and enterprise AI

Keep the personalization subtle and natural. Avoid references that don't
 genuinely enhance my understanding of the concept.
"""

prompt_template = PromptTemplate.from_template(prompt_template_str)

model = init_chat_model("gpt-6-luna", model_provider="openai")

def generate_explanation(input_text):
  prompt = prompt_template.format(concept=input_text)
  response = model.invoke(prompt)
  return response.text

demo = gr.Interface(
    fn=generate_explanation,
    inputs=[gr.Textbox(label="Input Text", lines=1)],
    outputs=[gr.Textbox(label="Response", lines=5)],
    flagging_mode="never",
    title="LLM Demo",
    description="This is a demo of a simple LLM application"
)

# demo.launch()


  
from langchain_core.prompts import PromptTemplate

prompt_template_str = "... {input_text} ..."
prompt_template = PromptTemplate.from_template(prompt_template_str)
prompt = prompt_template.format(input_text="your value")



from langchain.chat_models import init_chat_model
from langchain_core.prompts import PromptTemplate

# Model: gpt-6-luna | Provider: openai

prompt_template_str = """
You are a career advisor for software professionals.

# Task
Recommend 5 job roles that match my skills:
1. {skill_1}
2. {skill_2}
3. {skill_3}
4. {skill_4}
5. {skill_5}

# About me
- I have a degree in Information Systems.
- I have about 3 years of backend development experience.
- I improve through steady practice. With enough time, I can outperform people who rely on talent alone.

# Rules
1. Recommend only roles where at least one of my skills is part of the daily work.
2. Explain why each role suits me by naming the exact skill it uses.
3. Describe each role in no more than 25 words.
4. Name one of my skills that I would develop further in each role.
5. Order the roles from the strongest match to the weakest.
6. Mention my background only when it affects how well a role fits. Keep it subtle and natural.
7. If any skill is missing or still appears as a placeholder, ask me for it and do not recommend any roles yet.

# Output format
Use this format for each role, with no introduction or conclusion:

[Number]. [Job title]
Description: [no more than 25 words]
Why it fits: [one sentence naming the matching skill]
Skill to develop: [one skill from my list]
"""


prompt_template = PromptTemplate.from_template(prompt_template_str)

model = init_chat_model("gpt-6-luna", model_provider="openai")

def generate_explanation(*args):
    skills = {f"skill_{i}": skill for i, skill in enumerate(args, start=1)}
    prompt = prompt_template.format(**skills)
    response = model.invoke(prompt)
    return response.text


result = generate_explanation("problem solver", "good researcher", "analytical", "critical", "ambition")
print(result)


