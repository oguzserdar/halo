module cell_d4ca77 (
    input clk,
    input srst_n,
    input step,
    input set,
    input [5:0] init,
    output reg [5:0] out
);
  always @(posedge clk) begin
    if (!srst_n) out <= 6'd43;
    else if (set) out <= init;
    else if (step) out <= {out[0], out[5:1]} ^ ({6{out[0]}} & 6'b000110);
  end
endmodule
