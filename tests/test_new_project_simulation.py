import os
import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestNewProjectSimulation(unittest.TestCase):
    def setUp(self):
        self.workspaces_root = REPO_ROOT / "workspaces"
        self.sim_project_dir = self.workspaces_root / "sim-ecommerce-checkout"
        if self.sim_project_dir.exists():
            shutil.rmtree(self.sim_project_dir, ignore_errors=True)
        self.sim_project_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        if self.sim_project_dir.exists():
            shutil.rmtree(self.sim_project_dir, ignore_errors=True)

    def test_complete_new_project_lifecycle(self):
        # 1. Inicializacao do Git independente no projeto
        res = subprocess.run(["git", "init", "-b", "main"], cwd=str(self.sim_project_dir), capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"git init falhou: {res.stderr}")

        # Configura usuario git local no projeto para isolamento estrito
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(self.sim_project_dir), check=True)
        subprocess.run(["git", "config", "user.email", "test@neuralclaw.local"], cwd=str(self.sim_project_dir), check=True)

        # 2. Forja da estrutura do projeto simulado (FastAPI / Python)
        (self.sim_project_dir / "src").mkdir()
        (self.sim_project_dir / "src" / "__init__.py").touch()
        (self.sim_project_dir / "tests").mkdir()
        (self.sim_project_dir / "tests" / "__init__.py").touch()

        pyproject_content = """[project]
name = "sim-ecommerce-checkout"
version = "0.1.0"
dependencies = ["fastapi", "pydantic"]
"""
        with open(self.sim_project_dir / "pyproject.toml", "w", encoding="utf-8") as f:
            f.write(pyproject_content)

        checkout_code = """from typing import List, Dict

def calculate_cart_total(items: List[Dict[str, float]], discount_percent: float = 0.0) -> float:
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("Invalid discount")
    subtotal = sum(item["price"] * item.get("quantity", 1) for item in items)
    return round(subtotal * (1 - (discount_percent / 100)), 2)
"""
        with open(self.sim_project_dir / "src" / "checkout.py", "w", encoding="utf-8") as f:
            f.write(checkout_code)

        test_code = """import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.checkout import calculate_cart_total

def test_checkout():
    cart = [{"price": 50.0, "quantity": 2}, {"price": 25.0, "quantity": 1}]
    assert calculate_cart_total(cart, 10.0) == 112.50
    assert calculate_cart_total(cart, 0.0) == 125.00

if __name__ == "__main__":
    test_checkout()
    print("ALL TESTS PASSED")
"""
        with open(self.sim_project_dir / "tests" / "test_checkout.py", "w", encoding="utf-8") as f:
            f.write(test_code)

        # 3. Execucao dos testes unitarios do projeto
        run_test = subprocess.run(["python", "tests/test_checkout.py"], cwd=str(self.sim_project_dir), capture_output=True, text=True)
        self.assertEqual(run_test.returncode, 0, f"Testes do projeto falharam: {run_test.stderr}")
        self.assertIn("ALL TESTS PASSED", run_test.stdout)

        # 4. Execucao do gerador agnostico de Grimorio (/selar-projeto)
        generator_script = (REPO_ROOT / "scripts" / "tools" / "selar_projeto_generator.py").resolve()
        selar_res = subprocess.run([
            "python", str(generator_script), 
            str(self.sim_project_dir), 
            "Implementacao do calculo de checkout com desconto e testes", 
            "Integrar gateway de pagamento"
        ], capture_output=True, text=True)
        self.assertEqual(selar_res.returncode, 0, f"selar_projeto falhou: {selar_res.stderr}")

        project_tree_file = self.sim_project_dir / "PROJECT-TREE.md"
        self.assertTrue(project_tree_file.exists(), "PROJECT-TREE.md nao foi criado")
        with open(project_tree_file, "r", encoding="utf-8") as f:
            tree_content = f.read()
        self.assertIn("SIM-ECOMMERCE-CHECKOUT", tree_content)
        self.assertIn("Python", tree_content)
        self.assertIn("checkout.py", tree_content)

        # 5. Simulacao do /salvar-projeto (Stage e Commit local com seguranca)
        subprocess.run(["git", "add", "."], cwd=str(self.sim_project_dir), check=True)
        commit_res = subprocess.run([
            "git", "commit", "-m", "feat(checkout): implementacao de regras de carrinho e testes"
        ], cwd=str(self.sim_project_dir), capture_output=True, text=True)
        self.assertEqual(commit_res.returncode, 0, f"Commit falhou: {commit_res.stderr}")

        # 6. Verificacao de Isolamento Estrito: NeuralClaw NAO pode ter sido tocado
        nc_status = subprocess.run(["git", "status", "--porcelain"], cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertNotIn("sim-ecommerce-checkout", nc_status.stdout)

if __name__ == "__main__":
    unittest.main()
