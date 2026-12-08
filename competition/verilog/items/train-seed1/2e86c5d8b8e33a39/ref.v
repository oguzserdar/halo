module logic_2d5124 (
    input clk,
    input rst,
    input en,
    input load,
    input [7:0] din,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 8'd224;
    else if (load) q <= din;
    else if (en) q <= {q[0], q[7:1]} ^ ({8{q[0]}} & 8'b01010000);
  end
endmodule
