module block_039852 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [4:0] din,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 5'd17;
    else if (load) q <= din;
    else if (en) q <= {q[3:0], q[4]} ^ ({5{q[4]}} & 5'b10000);
  end
endmodule
