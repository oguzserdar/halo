module block_4d196f (
    input clk,
    input rst_n,
    input en,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 8'd73;
    else if (en) q <= {q[6:0], q[7]} ^ ({8{q[7]}} & 8'b00000100);
  end
endmodule
