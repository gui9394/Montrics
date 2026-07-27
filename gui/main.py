import webview
import os
import sys

def main():
    # Resolve the path to index.html
    current_dir = os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(current_dir, 'frontend', 'index.html')
    
    # Check if we are running in a bundle or directly
    if not os.path.exists(html_path):
        print(f"Error: Could not find {html_path}")
        sys.exit(1)
        
    # Try to create the webview window, fallback to browser if GTK/Qt fails
    try:
        import webview
        window = webview.create_window(
            'PcMon Configuration',
            url=f'file://{html_path}',
            width=850,
            height=700,
            resizable=True,
            background_color='#0f0f13'
        )
        webview.start(debug=True)
    except Exception as e:
        print(f"\n[Aviso] PyWebView falhou ao carregar as dependências gráficas (GTK/Qt): {e}")
        print("Abrindo a interface usando o navegador padrão do sistema...")
        import webbrowser
        webbrowser.open(f'file://{html_path}')

if __name__ == '__main__':
    main()
