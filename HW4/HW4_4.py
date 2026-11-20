import numpy as np
import matplotlib.pyplot as plt


def f(x):
    return (8 * x**8 - 12 * x**7 - 62 * x**6 + 89 * x**5
            + 156 * x**4 - 215 * x**3 - 126 * x**2 + 186 * x)
def f_prime_exact(x): #Hand derived
    return (64 * x**7 - 84 * x**6 - 372 * x**5 + 445 * x**4
            + 624 * x**3 - 645 * x**2 - 252 * x + 186)

def five_point_derivative(func, h):
    def derivative(x):
        return (func(x - 2 * h) - 8 * func(x-h) + 8*func(x+h) - func(x+2*h)) / (12 * h)
    return derivative #Takes a function and step size, computes new function that approximates func' via the given eq

x = np.linspace(-2.5, 2.5, 600) #Plotting
d_h2 = five_point_derivative(f, 1/2)
d_h16 = five_point_derivative(f, 1/16)

plt.figure(figsize = (9,6))
plt.plot(x, f_prime_exact(x), "k-", lw = 2.5, label = "Analytical f(x)")
plt.plot(x, d_h2(x), 'r--', lw=1.5, label = "5-point, h=1/2")
plt.plot(x, d_h16(x), "b:", lw=2, label="5-point, h = 1/16")
plt.xlabel("x")
plt.ylabel("f'(x)")
plt.title("Analytical vs 5-point derivative")
plt.legend()
plt.grid(alpha=0.3)
plt.show()

print("max |error| h=1/2  :", np.max(np.abs(d_h2(x) - f_prime_exact(x))))
print("max |error| h=1/16 :", np.max(np.abs(d_h16(x) - f_prime_exact(x))))

