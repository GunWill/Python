import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider
from preprocessing import preprocess
from scipy.ndimage import convolve

# def compute_gradient(image): Step 3
#     Gx = np.zeros_like(image, dtype=np.float64) #Gradient in x direction
#     Gy = np.zeros_like(image, dtype=np.float64) #Gradient in y direction

#     Gx[1:-1, 1:-1] = (image[1:-1, 2:] - image[1:-1, :-2]) / 2 #Compute Gx using centered finite differences

#     Gy[1:-1,1:-1] = (image[2:, 1:-1] - image[:-2, 1:-1]) / 2 #Same for Gy

#     Gx = Gx / (np.max(np.abs(Gx)) + 1e-10)
#     Gy = Gy / (np.max(np.abs(Gy)) + 1e-10)

#     return Gx, Gy

def compute_gradient(image): # Step 6 -> Using Sobel Operator
    sobel_x = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype = np.float64)
    sobel_y = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype = np.float64)

    Gx = convolve(image, sobel_x, mode='reflect')
    Gy = convolve(image, sobel_y, mode='reflect')

    Gx = Gx / (np.max(np.abs(Gx)) + 1e-10)
    Gy = Gy / (np.max(np.abs(Gy)) + 1e-10)
    return Gx, Gy

def threshold_gradient(Gx, Gy, threshold):
    gradient_magnitude = np.sqrt(Gx**2 + Gy**2) #Compute L2 norm of gradient

    return gradient_magnitude > threshold

def apply_edge_mask(image, mask):

    masked_image = image.copy()
    masked_image[mask] = 0 #Create copy and set pixels where mask is true
    return masked_image

def load_image(filename):
    while True:
        try:
            image = preprocess(filename)
            return image 
        except FileNotFoundError:
            print(f"Error: File '{filename}' not found")
            filename = input("Enter a valid image filename:")
        except Exception as e:
            print(f"Error loading image: {e}")
            filename = input("Enter a valid image filename:")
            
        
        

def main():
    filename = input("Enter image filename: ")

    image = load_image(filename)

    Gx, Gy = compute_gradient(image)

    fig, ax = plt.subplots(figsize=(10,8))
    plt.subplots_adjust(bottom = 0.2)
    original_ax = plt.subplot(1,2,1)
    original_ax.imshow(image, cmap = 'grey')
    original_ax.set_title("Original Image")
    original_ax.axis('off')

    edge_ax = plt.subplot(1,2,2)
    edge_ax.set_title("Edge Detection")
    edge_ax.axis('off')

    threshold = 0.1
    mask = threshold_gradient(Gx, Gy, threshold) #Copmute initial edge mask & apply to image
    masked_image = apply_edge_mask(image, mask)
    edge_display = edge_ax.imshow(masked_image, cmap = 'grey')

    ax_threshold = plt.axes([0.2, 0.1, 0.65, 0.03])
    slider_threshold = Slider(
        ax_threshold,
        'Threshold',
        0,
        1,
        valinit=threshold,
        valstep=0.01
    )
    def update(val):
        #Update for slider
        threshold = slider_threshold.val
        mask = threshold_gradient(Gx, Gy, threshold)
        masked_image = apply_edge_mask(image, mask)
        edge_display.set_data(masked_image) #Update image
        edge_ax.set_title(f"Edge Detection (Threshold: {threshold:.2f})")
        fig.canvas.draw_idle()
    slider_threshold.on_changed(update) #Attach the update function to the slider

    plt.show()
if __name__ == "__main__":
    main()