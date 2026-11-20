import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import minimize_scalar

def pos(t):
    return -156 - (1/8) * np.exp(t - 447) + 78 * (np.exp(-t / 500) + np.exp(t/500))

def second_derivative(func, h):
    def d2(t):
        return (func(t + h) - 2* func(t) + func(t -h)) / h**2 #Numerical second derivative formula
    return d2

accel = second_derivative(pos, 0.1) #accel in km/s^2


t_plot = np.linspace(0.1, 450, 1000) #start at 0.1 to stay >=0 for t-h

fig, ax = plt.subplots(2, 1, figsize=(9, 8), sharex=True)
ax[0].plot(t_plot, pos(t_plot), "b-")
ax[0].set_ylabel("Position (km)")
ax[0].set_title("Rocket position and acceleration")
ax[0].grid(alpha=0.3)

ax[1].plot(t_plot, accel(t_plot), "r-")
ax[1].set_ylabel("Acceleration (km/s^2)")
ax[1].set_xlabel("Time (s)")
ax[1].grid(alpha=0.3)

res = minimize_scalar(lambda t: -accel(t), bounds = (0.1, 450), method = "bounded", options={"xatol":1e-8}) #Minimize negative of accel
t_peak = res.x
a_peak = -res.fun

ax[1].plot(t_peak, a_peak, "ko", label=f"Max: {a_peak:.3e} km/s^2 at t = {t_peak:.1f} s")
ax[1].legend()
plt.show()

print(f"Peak acceleration (numerical) = {a_peak:.6e} km/s^2 at t = {t_peak:.3f} s")
print(f"Acceleration at t = 450 = {accel(450.0):.6e} km/s^2 ")
