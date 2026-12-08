module logic_5308ef_tbl (
    input clk,
    input rst,
    input [2:0] x,
    output [2:0] y
);
  reg [1:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (rst) st <= 2'd0;
    else
      case (st)
        2'd0: case (x) 3'd0: st <= 2'd0; 3'd1: st <= 2'd0; 3'd2: st <= 2'd0; 3'd3: st <= 2'd0; 3'd4: st <= 2'd1; 3'd5: st <= 2'd1; 3'd6: st <= 2'd2; 3'd7: st <= 2'd2; endcase
        2'd1: case (x) 3'd0: st <= 2'd1; 3'd1: st <= 2'd0; 3'd2: st <= 2'd1; 3'd3: st <= 2'd0; 3'd4: st <= 2'd1; 3'd5: st <= 2'd0; 3'd6: st <= 2'd1; 3'd7: st <= 2'd0; endcase
        2'd2: case (x) 3'd0: st <= 2'd2; 3'd1: st <= 2'd3; 3'd2: st <= 2'd2; 3'd3: st <= 2'd3; 3'd4: st <= 2'd2; 3'd5: st <= 2'd3; 3'd6: st <= 2'd2; 3'd7: st <= 2'd3; endcase
        2'd3: case (x) 3'd0: st <= 2'd3; 3'd1: st <= 2'd3; 3'd2: st <= 2'd3; 3'd3: st <= 2'd3; 3'd4: st <= 2'd1; 3'd5: st <= 2'd1; 3'd6: st <= 2'd2; 3'd7: st <= 2'd2; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 3'd4;
      2'd1: o = 3'd2;
      2'd2: o = 3'd3;
      2'd3: o = 3'd5;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module logic_5308ef (
    input clk,
    input rst,
    input in_valid,
    input in_data,
    input out_ready,
    output in_ready,
    output out_valid,
    output out_data
);
  wire [2:0] x_w = {in_valid, in_data, out_ready};
  wire [2:0] y_w;
  logic_5308ef_tbl u_tbl (.clk(clk), .rst(rst), .x(x_w), .y(y_w));
  assign {in_ready, out_valid, out_data} = y_w;
endmodule
