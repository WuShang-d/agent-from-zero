from agent.agent import agent_loop
from environment.hook import trigger_hooks

if __name__ == "__main__":
    print("输入问题，回车发送。输入 q 退出。\n")
    
    history = []
    while True:
        try:
            query = input("\033[36mUser: >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break
        if query.strip().lower() in ("q", "exit", ""):
            print(f"Bye!")
            break
        trigger_hooks("UserPromptSubmit", query)

        history.append({"role": "user", "content": query})
        agent_loop(history)
        print()
